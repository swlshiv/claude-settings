"""The confirm family of the merge tool (decision merge-split-by-family): the preview of `merge N`, `merge N --confirm` itself, and the after-merge entry of a pull request the queue merged.

merge/merge.py loads this file at its end, by path, as a new module for each copy of merge.py (`load_family`), so two copies of merge.py hold two copies of this code. It keeps each name here: `name = _cn.name`.
Each name that merge.py binds is read here as `_m.<name>` and never imported. `_m` is a view of that copy's own globals, set before this file runs. A patch of merge.<name> then reaches this code, and no copy reads another's names.
A name defined here is called here by its own name, so a test patches it as merge._cn.<name>; merge.py's own callers read the rebound merge.<name>.
This file never imports merge: under the guard the merge module is named merge_tool, so that import would load a second copy.
"""
_m = globals()["_m"]  # set by merge.py's load_family before this file runs; read as a global so that a static check sees it bound

def preview(root, cfg, cfgrel, n, host, lock, info=None):
    info = info or host.pr(n)
    _m.refuse_bad_pr(info)  # a draft is previewed, so its silent undos show before it is marked ready
    if info["draft"]:
        _m.say(f"merge: #{n} is a draft. This is a preview only; --confirm on a draft is the draft step, and it never merges.")
    base = info["base"]
    resumed = trailer = None
    tmp, wt = _m.open_worktree(root, info, base)  # the same tree confirm checks
    try:
        try:
            _m.undo_check(wt, f"origin/{base}", info.get("body", ""), lambda url: host.cited_run(url), info["head"])
            _m.debt_check(wt, f"origin/{base}", host, info, n)
            _m.refuse_dropped_lane(wt, f"origin/{base}", info["head"])
            stale, stands = _m.holds_base(wt, f"origin/{base}", info["head"])
            current = stale and ("BEHIND: " if "does not hold" in stale else "UNKNOWN: ") + stale + " --confirm refuses it."
            current = current or stands and stands + ". The green run stands."
        except _m.Dropped as e:  # one greppable line for a reader that scans the output for a verdict; the detail follows
            _m.say("BLOCKED: " + " ".join(str(e).splitlines()[:-1]).replace("  ", " ").strip())
            raise
        if base == cfg["defaultBranch"]:  # ids are claimed only on the default branch
            sc = _m.base_stamp_config(wt, tmp, cfgrel, f"origin/{base}")  # glossary-ok: the stamp tool in actions/stamp, a name moved unchanged, not a Verified line
            if sc:
                resumed = _m.own_claim(wt, sc, f"origin/{base}")
                trailer = _m.do_claim(wt, sc, f"origin/{base}")  # as confirm: a record still pending is claimed over a resumed claim too
    finally:
        _m.drop_worktree(root, tmp, wt)
    m = cfg.get("merge", {})
    held = lock.read(base)
    verdict, detail = _m.base_verdict(root, host, base)  # the red-main check's read
    refused = verdict == "unknown" or _m.red_beside(root, host, base, verdict)  # the cases red_base refuses; the rest of a red base merges
    _m.say(f"merge: PREVIEW for #{n} ({info['branch']} at {info['head'][:9]}). Nothing was pressed.",
        "  lock:   " + (_m.holder_text(base, held, lock.now()) if held and held[1] > lock.now() else "free"),
        f"  head checks: {host.head_state(n, **_m.proof_kw(_m.needs_head_proof(m.get('requiredChecks'))))}",  # with the keyword confirm passes: under "first-proof" a call with no needs_proof answers green and reads nothing
        f"  {base} run: {verdict}" + ("" if verdict == "green" else f": {detail}. --confirm refuses it unless --base-red-ok \"<reason>\" is given." if refused
                                     else f": {detail}. {_m.red_line(host)}. --confirm merges onto the red {base} (ruling Q5 v)."),
        "  base:   " + (current or f"holds {base}'s tip"),
        "  claim:  " + (f"already claimed ({resumed}); " + ((f"run `merge {n} --confirm` on the draft first: it runs the ready checks (" + ", ".join(m["readyChecks"]) + f"), then refuses this head, so run `merge {n} --ready` after they pass: it stops and names the ready mark to do by hand"
                         if m.get("readyChecks") else f"--confirm on the draft refuses this head, so run `merge {n} --ready`: it stops and names the ready mark to do by hand") if info["draft"] else "a run resumes at the wait")
                        if resumed and not trailer else trailer or "nothing to claim"),
        *([] if base == cfg["defaultBranch"] else [f"  ids:    stay pending: {base} is not the default branch ({cfg['defaultBranch']}); they are claimed when it merges there."]),
        f"  then:   push HEAD:{info['branch']} (the claim, if any), PUT pulls/<n>/merge with merge_method={m.get('method', '?')} and the head sha as the guard, no wait for checks. A confirm that pushes a claim stops there: run it again when the new head is green.",
        f"          move local {base}, run {len(m.get('afterMerge', []))} afterMerge command(s)" + (", delete the branch." if m.get("deleteBranch") else "."))

CLAIM_STEP_CITE = "(a claim is a commit, and the merge call reads only a head whose own checks are green, decision records-index-at-merge)"
FIRST_PROOF_REMEDY = " While the CI run of this head goes on, wait for it to finish, then run again. " + _m.PROOF_WAYS  # a pending proof under "first-proof"
QUEUE_PROOF_REMEDY = " A merge queue takes a green run of the live head {sha}, and a lane-lint PASS is no proof there: wait for its run to finish, then run again."  # a pending proof under "first-proof" and a queue: the one way to a proof

def confirm(root, cfg, cfgrel, n, host, lock, session="", info=None, red_ok="", expected_head=None, linted_head=None, lint_proof=None, draft_refusal=None):
    """`draft_refusal`: a callable(info) -> why this session may not run the draft step on a draft seen after the first read, or None (draft_records_refusal).
    `lint_proof`: a callable(info) -> True when a lane-lint PASS holds for that live head (lint_proves_head), None for a host that reads no comments. It is asked
    only when the head's own run is still pending: a PASS lifts a pending run, and main's run after the merge is the check
    (a red main's revert or fix is the top lane, and a PR may merge onto it: decision no-merge-onto-red-main). A finished red run and a PASS for another head are never lifted. A red main gates no PASS: it lifts a pending head as a green main does."""
    m = cfg.get("merge", {})
    info = info or host.pr(n)  # main read it once already, and the config came from that base. A read; the head compare after the lock covers a head that moves before the lock is ours
    base = info["base"]  # the PR's own base; read again under the lock
    base_ref = f"origin/{base}"
    if info["draft"]:  # the draft step: no lock, no claim, no wait, never a merge
        return _m.draft_step(root, cfg, n, host, info)
    if _m.queue_merged(host, info):  # the queue merged it: only the after-merge steps are left
        return confirm_merged(root, cfg, n, host, info)
    lock.holder = {"pr": n, "branch": info["branch"], "session": session}
    lifts = {}  # each reason flag that lifts a check in this run, for the merge commit message
    queued = bool(getattr(host, "queue_rule", lambda: None)())  # read before any lock: a run under a merge_queue rule takes the lock only for its enqueue span (below), a PUT merge takes it here. A failed read stops here, before any push. The read is kept for the run
    token = None  # None: no lock is held (a queue run outside its enqueue span, or a lock released before the draft step)
    if not queued:
        with _m.timed_phase("lock"):
            token = _m.take_merge_lock(lock, base)
    host.use_memo = False  # a merge reads each state fresh (Host.use_memo)
    host.before_wait = getattr(lock, "extend_for", None) if token is not None else None  # a rate wait extends the lock first (standing-merge-grant), so the fixed TTL need not cover it
    tmp = wt = claim_sha = None
    no_ci = _m.waits_on_no_check(m.get("requiredChecks"))  # "none" and "first-proof" wait on no job, so a claim pushes and merges in one run and no run of main is read (Host.base_state) (decision private-repos-no-ci)
    needs_proof = _m.needs_head_proof(m.get("requiredChecks"))  # "first-proof": CI is live on the base, so the head needs a proof as a list does, and "none" reads no run (decision merge-needs-current-base)
    heal = base == cfg["defaultBranch"]  # only there does a clean merge of the base carry the proof of the head under it (proven_head; decision merge-needs-current-base, rule d)
    judge = None  # the prose judge's plan, built under the lock and run after it is released
    where_else = None  # the where-else judge's plan, built and run the same way
    try:
        info = host.pr(n)
        _m.refuse_bad_pr(info)
        if expected_head and not _m.relayed_head_holds(root, info["branch"], expected_head, info["head"], base, lambda: heal):  # moved between main's read and the lock: still before any claim
            raise _m.Stop(_m.HEAD_MOVED.format(n=n))
        if linted_head and info["head"] != linted_head:  # the lane-lint PASS names linted_head; a push since then was not linted
            raise _m.Stop(f"the head of #{n} moved from {linted_head[:9]} to {info['head'][:9]} after {linted_head[:9]} was checked. {_m.PROOF_WAYS.format(n=n)} Then join again. {_m.LANE_LINT_CITE} Nothing was claimed or pushed.")
        if info["base"] != base:
            raise _m.Stop(f"the base of #{n} changed from {base} to {info['base']} while the lock was taken {_m.BASE_CITE}. Nothing was claimed or pushed.")
        host.take_base = base
        if info["draft"]:  # it turned draft after the first read: the draft step, never a merge
            if token is not None:
                lock.release(base, token)  # the draft step takes no lock, and its ready checks wait on the CPU with no time cap, longer than LOCK_TTL_SECONDS: no wait runs under the lock
            token = host.before_wait = None
            why = draft_refusal(info) if draft_refusal else None  # the step marks the pull request ready, so the draft rule is judged on this read too
            if why:
                raise _m.Stop(why + " " + _m.ROLE_CITE)
            return _m.draft_step(root, cfg, n, host, info)
        with _m.timed_phase("main-run"):  # the base reads sit inside it, so their owner calls file under it
            host.required_names()  # an empty or unreadable list stops here, before anything is pushed
            queue = getattr(host, "queue_rule", lambda: None)()  # the base's merge_queue rule, or None: under one the merge call is an enqueue, never the PUT. A failed read stops here, before any push
            _m.record_lift(lifts, _m.RED_FLAG, _m.red_base(root, host, base, red_ok))
        branch = info["branch"]
        with _m.timed_phase("open-head"):
            tmp, wt = _m.open_worktree(root, info, base)  # the fetch that makes the head readable below
        refused = _m.head_config_refusal(root, info["head"], base)  # a head stamp the running tool cannot read must stop before any claim or push, as on the ready path
        if refused:
            raise _m.Stop(f"{refused} #{n} was not claimed or merged. {_m.HEAD_CONFIG_CITE}")
        lane_head = _m.head_under_claims(wt, cfgrel, base, info["head"]) if base == cfg["defaultBranch"] else info["head"]  # the head a cited run and the relayed yes name
        _m.extend_lock(lock, _m.UNDO_CHECK_LOCK_SECONDS)
        _m.undo_check(wt, base_ref, info.get("body", ""), lambda url: host.cited_run(url), lane_head)
        _m.refuse_dropped_lane(wt, base_ref, info["head"])
        stale, stands = _m.holds_base(wt, base_ref, info["head"])  # rule M3: a clean merge-tree against the tip, read before the claim
        if stale:
            raise _m.Stop(stale + " This run claimed nothing.")
        if stands:
            _m.say(f"merge: {stands}. The green run stands.")
        clash = _m.section_clash(wt, base_ref)  # before the checks wait, the claim and any push: the claim numbers pending records only, so no later step reads a section number
        if clash:
            raise _m.Stop(clash)
        sc = _m.base_stamp_config(wt, tmp, cfgrel, base_ref)  # None: no config or no kinds, so no claim and no stamp  # glossary-ok: base_stamp_config is the existing function name, read by its tests
        def waited_for_head(pushed_sha, wait, stays):
            """Under a queue (no merge lock is held): run `wait` (a bounded wait on GitHub or a run), then re-read the pull request:
            it must still be on `base` at `pushed_sha`, the head this run pushed."""
            wait()
            again = host.pr(n)
            if again["head"] != pushed_sha or again["base"] != base:
                raise _m.Stop(f"#{n} moved while its pushed head {pushed_sha[:9]} was waited for (it reads {again['head'][:9]} on {again['base']}). {stays} Nothing was enqueued. Run again {_m.QUEUE_CITE}")

        resumed = _m.own_claim(wt, sc, base_ref) if base == cfg["defaultBranch"] else None
        claimed, trailer = bool(resumed), None  # claimed: the pushed commit holds a Record-claim
        pushed = False  # true once this run pushed a commit: the run stops there, and the next confirm reads that commit's checks
        with _m.timed_phase("head-checks"):
            _m.say("merge: checking the head's checks and runs ...")  # before the read, which can block
            proof = info["head"] if (no_ci and not needs_proof) or not heal else _m.proven_head(wt, info["head"], base, lambda: heal)  # only a clean merge of the base carries the proof of the head under them; a resumed claim is not one: the claim commit's own checks are read, never the head under it
            state = "green" if no_ci and not needs_proof else host.head_state(n, proof, **_m.proof_kw(needs_proof))  # under none no run is read, whatever host answers
            not_green = _m.head_not_green(state)
            own = None  # the live head's own state, read once when this tool's commits sit on the proof
            if proof != info["head"]:
                own = host.head_state(n, info["head"], **_m.proof_kw(needs_proof))
                failed_proof = _m.head_check_failed(state)
                if _m.head_not_green(own) is None and not state.startswith("unknown (") and (not failed_proof or _m.ran_job(host, info["head"], _m.LINT_JOB)):  # a green run of the live head itself proves it over a pending or skipped read of the head under it (a draft's skipped rollup is no failure of this head). A proof that could not be read still refuses; one red only from cancelled checks and runs is no failure and reads like a pending one. A proof that failed a job is covered only by a live run that ran its checks job (owner, 20:31 CST Nov 25 2026, reversing ruling R1 for that case)
                    earlier = host.failed_attempts(proof) if _m.head_check_red(state) and not failed_proof else []  # a cancel-only proof: its latest rows hold no failure, but an earlier attempt whose re-run the next push cancelled may have failed. A proof whose latest rows failed is already read, and needs no second read
                    if earlier:
                        raise _m.Stop(f"the checks of the proven head {proof[:9]} hold a failed attempt that a later one cancelled, so the own run of {info['head'][:9]} does not cover it, and nothing was claimed or pushed {_m.GREEN_CITE}: {'; '.join(earlier)}.")
                    _m.say(f"merge: the own run of {info['head'][:9]} is green, so it is the proof, not the checks of {proof[:9]} under it" + (f", which failed ({failed_proof}); the own run ran its {_m.LINT_JOB} job." if failed_proof else "."))
                    proof, state, not_green = info["head"], own, None
                else:
                    _m.say(f"merge: {info['head'][:9]} is only clean merges of the base on {proof[:9]}, so the checks of {proof[:9]} are the proof.")
                    if queue:  # a queue takes a green head: the commits above the proof need a run of their own
                        raise _m.Stop(f"the own run of {info['head'][:9]} is not green ({_m.head_not_green(own)}), and a merge queue takes a green head, not the proof of {proof[:9]} under it. Nothing was claimed or pushed {_m.QUEUE_CITE}")
                    host.pending_lifted = True  # the merges above the proof have no run of their own: GitHub reads a required check on them pending (BLOCKED), and that one cause goes on to the PUT, as for a lint PASS
                    if not_green and state.startswith("pending: ") and _m.head_check_red(own):  # a pending read under the head must not hide that the head's own run failed
                        raise _m.Stop(f"the own run of {info['head'][:9]} is red, so the pending checks of {proof[:9]} under it do not cover it, and nothing was claimed or pushed {_m.GREEN_CITE}: {_m.head_not_green(own)}.")
            if not_green and state.startswith("pending: ") and not queue and lint_proof and lint_proof(info):  # not under a queue: it takes a green head only
                _m.say(f"merge: the head's run is still pending ({state[len('pending: '):]}), and a lane-lint PASS names {info['head'][:9]}, so the run does not hold the merge "
                    f"(owner, 2026-11-15 18:21 CST: {base}'s run after the merge is the check, and a red {base} reverts it).")
                host.pending_lifted = True
                not_green = None
            if not_green and state.startswith("unknown ("):  # a read that could not run, a network fault included, is not a verdict on the head
                raise _m.Stop(f"{not_green}. Nothing was claimed or pushed. {_m.GREEN_CITE}")
            if not_green:
                raise _m.Stop(f"{_m.checks_read_of(proof, info['head'])} are not green, so nothing was claimed or pushed {_m.GREEN_CITE}: {not_green}."
                           + ((QUEUE_PROOF_REMEDY.format(sha=info["head"][:9]) if queue else FIRST_PROOF_REMEDY.format(n=n)) if needs_proof and state.startswith("pending: ") else ""))
            if proof != info["head"] and not not_green:  # the carried proof covers a run that has not finished, never one that failed or that this tool could not read, a lane-lint PASS on the pending proof included (decision merge-needs-current-base)
                if _m.head_check_red(own):
                    raise _m.Stop(f"the own run of {info['head'][:9]} is red, so the green proof of {proof[:9]} under it does not cover it, and nothing was claimed or pushed {_m.GREEN_CITE}: {_m.head_not_green(own)}.")
                if own.startswith("unknown ("):
                    raise _m.Stop(f"{_m.head_not_green(own)}, the own run of {info['head'][:9]} above the proven {proof[:9]}. Nothing was claimed or pushed. {_m.GREEN_CITE}")
            if not queue and not (no_ci and not needs_proof) and getattr(host, "fast_only", lambda sha: False)(proof):  # the fast-PR run's green rollup proves no suite: only a merge group runs one
                raise _m.Stop(_m.FAST_ONLY_STOP.format(sha=proof[:9], job=_m.QUEUE_DEFERRED_JOB))
        if base != cfg["defaultBranch"]:
            if _m.head_claim(wt):  # an old claim would put real ids into a branch that is not the default
                raise _m.Stop(f"{info['head'][:7]} on {branch} holds a Record-claim, and {base} is not the default branch {_m.STAMP_CITE}. Revert that commit and run again.")  # glossary-ok: the stamp tool in actions/stamp, a name moved unchanged, not a Verified line
            _m.say(f"merge: {base} is not the default branch. Ids stay pending; nothing to claim.")
        else:
            trailer = _m.do_claim(wt, sc, base_ref) if sc else None  # over a resumed claim too: a record still pending gets a claim commit of its own
            claimed = bool(resumed or trailer)
            if resumed and not trailer:
                claim_sha = info["head"]
                _m.say(f"merge: resumed. {branch} already holds the claim {resumed}.")
            if trailer:  # the head was read green above, before this push cancels its run
                with _m.timed_phase("record-claim"):  # the claim commit, its push and, with no CI, the wait for GitHub to show it
                    _m.require_lock(lock)
                    claim_sha = _m.commit_claim(wt, trailer)
                    _m.push_branch(wt, branch)
                    pushed = True
                    _m.say(f"merge: {trailer} pushed to {branch} at {claim_sha[:9]}.")
                    if no_ci:  # no run starts on the pushed commit, so there is no second step to wait for: the merge call names it once GitHub shows it
                        if queue:  # the wait is up to five minutes
                            waited_for_head(claim_sha, lambda: _m.wait_claimed_head(host, n, claim_sha, branch), f"The claim stays on {branch}.")
                        else:
                            _m.wait_claimed_head(host, n, claim_sha, branch)
            elif not resumed:
                _m.say("merge: nothing to claim.")
        sha = claim_sha or info["head"]
        under = None if claim_sha or base != cfg["defaultBranch"] else _m.claim_under_head(wt, base_ref)  # a rerun over a merge commit on its claim: the claim is kept, never reverted
        if under and under == info["head"]:  # the head is the claim itself, and own_claim found a number taken: no merge commit sits on it, so a failure reverts it
            claim_sha, under = under, None
        kept = claim_sha or under

        def fail(why):
            if under:  # a revert of a merge commit would undo the base's own work in the branch
                raise _m.Stop(f"{why}\nmerge: the claim {under[:9]} stays on {branch}, under the head {sha[:9]}, untouched {_m.BASE_CITE}. Fix the cause and run again.")
            if claim_sha:
                if not _m.os.path.exists(_m.os.path.join(wt, ".git")):  # the tree is gone (swept or cleaned): the revert needs one
                    _m.shutil.rmtree(tmp, ignore_errors=True)
                    _m.git(root, "worktree", "unlock", wt)
                    _m.git(root, "worktree", "prune")
                    _m.os.makedirs(tmp)
                    c, out = _m.git(root, "worktree", "add", "-q", "--detach", "--lock", "--reason", f"merge tool, pid {_m.os.getpid()}", wt, claim_sha)
                    if c:
                        raise _m.Stop(f"{why}\nmerge: the worktree is gone and cannot be rebuilt ({out}). The claim {claim_sha[:9]} stays on {branch}. Run again to resume, or revert it by hand.")
                if _m.revert_claim(root, wt, branch, claim_sha):  # the stamp's remedy asks for a new claim, which the next confirm makes on the reverted head
                    why += f"\nmerge: the claim is reverted, so its records are pending again. Run `merge {n} --confirm` when the new head is green: it claims free numbers."
            raise _m.Stop(why)

        def unproven(what, detail):  # a read after the claim push could not run: the result is unknown, so the claim stays
            if not kept:  # nothing was pushed, so nothing is kept
                raise _m.Stop(f"{what} {_m.READ_CITE}\n{detail}")
            raise _m.Unproven(f"the result is unknown: {what}. The claim {kept[:9]} stays on {branch} and no revert was made. Rerun merge to resume {_m.REFUSED_CITE}.\n{detail}")

        merging = False  # true while the merge call runs: its answer is lost, not refused
        try:  # after the push only a Stop may leave. A read that could not run is unknown (Unproven); any other error reverts the claim first
            def prove(stop):
                """Read the branch against the base tip fetched now.
                stop(why) refuses. It waits on no CI run; the undo and debt checks run under a lock extended before each."""
                c, out, _ = _m.retry_net(lambda: _m.git(root, "fetch", "-q", "origin", f"+refs/heads/{base}:refs/remotes/origin/{base}"), getattr(host, "pause", _m.time.sleep), what=f"the fetch of {base}")
                if _m.is_net(c, out):  # a network error is not a refusal: the claim stays
                    raise _m.NetStop(f"network error on the fetch of origin {base}, still failing after {_m.NET_RETRIES} retries. The claim stays on {branch}. Run again to resume.\n{out}")
                if c:  # never check against a stale base tip
                    unproven(f"cannot fetch origin {base}, so the claim cannot be proved fresh {_m.BASE_CITE}", out)
                if not _m.os.path.exists(_m.os.path.join(wt, ".git")):  # before the reads below: on a missing tree they fail as unknown
                    unproven("the worktree is gone, so the claim cannot be proved fresh " + _m.BASE_CITE, "")
                def checked(call):  # main may have moved during the wait: read the branch against the tip fetched just now
                    try:
                        call()
                    except _m.Unread as e:  # a history read that could not run; a finding is Dropped, and refuses
                        unproven("a check could not read the history", str(e))
                    except _m.Stop as e:
                        stop(str(e))
                _m.require_lock(lock)  # outside checked, as the extension below: a lost lock is a NetStop, and the claim stays
                _m.extend_lock(lock, _m.UNDO_CHECK_LOCK_SECONDS)  # outside checked: a lock that cannot be extended is a NetStop, and the claim stays
                checked(lambda: _m.undo_check(wt, base_ref, info.get("body", ""), lambda url: host.cited_run(url), lane_head))
                try:  # the config is the base tip's, read just after the fetch
                    stamp_cfg = _m.base_stamp_config(wt, tmp, cfgrel, base_ref)  # glossary-ok: the stamp tool in actions/stamp, a name moved unchanged, not a Verified line
                except _m.Unread as e:
                    unproven("the base config could not be read", str(e))
                except _m.Stop as e:
                    stop(str(e))
                if claimed and not stamp_cfg:  # glossary-ok: the stamp tool in actions/stamp, a name moved unchanged, not a Verified line
                    stop(f"base lost its config: {cfgrel} on {base_ref} no longer holds stamp kinds, so the claim cannot be proved fresh {_m.STAMP_CFG_CITE}.")  # glossary-ok: the stamp tool in actions/stamp, a name moved unchanged, not a Verified line
                c, out = _m.node_stamp(wt, stamp_cfg, "check", base_ref) if stamp_cfg else (0, "")  # each claimed number must still be free on the base tip  glossary-ok: the stamp tool in actions/stamp, a name moved unchanged, not a Verified line
                if c or "UNKNOWN:" in out:
                    why = str(_m.stamp_stop("the base moved and the claim is stale, or the check could not read the base " + _m.STAMP_RUN_CITE, out))  # glossary-ok: the stamp tool in actions/stamp, a name moved unchanged, not a Verified line
                    if not c:  # exit 0 with an UNKNOWN line: the stamp could not read the base. A taken number exits non-zero
                        unproven("the stamp check could not read the base", why)
                    stop(why)
                try:  # the base may have moved since the read before the claim: the merge-tree of the head against the tip fetched now
                    stale, stands = _m.holds_base(wt, base_ref, sha, raise_unread=True)
                except _m.Unread as e:
                    unproven("the base read could not run", str(e))
                if stale:
                    stop(stale)
                if stands:
                    _m.say(f"merge: {stands}. The green run stands.")

            with _m.timed_phase("prove"):
                prove(fail)
            if pushed and not no_ci:  # the first step of two: the pushed commit's own checks start now, and the merge call waits for the next confirm
                _m.say(f"merge: the claim is pushed to {branch} at {claim_sha[:9]}. Nothing was merged. Run --confirm again when the new head is green. {CLAIM_STEP_CITE}")
                return 0
            if queue:  # the one lock span of a queue run: the queue-entry read, the merge-trees, the guard section number reads and the enqueue call, so no other enqueue slips in between them. The claim, its push, prove and every wait ran unlocked above, and the fetch of the branch heads runs before the take
                _m.fetch_branch_heads(wt)  # a head it fails to bring in reads as unknown in queue_clash, which refuses
                with _m.timed_phase("enqueue-lock"):  # the lock take, the clash check and the enqueue call, so their owner calls file under it
                    try:
                        token = _m.take_merge_lock(lock, base, patient=True)
                    except _m.Held as e:
                        if not kept:
                            raise
                        raise _m.Held(f"{e} The claim {kept[:9]} stays on {branch}, and the next run resumes it. {_m.LOCK_CITE}") from e
                    host.before_wait = getattr(lock, "extend_for", None)

                    def unlock():
                        nonlocal token
                        if token is not None:
                            lock.release(base, token)
                            token = host.before_wait = None

                    clash = _m.queue_clash(host, wt, n, sha, base_ref)
                    if clash:
                        fail(clash)
                    _m.require_lock(lock)
                    return _m.enqueue_step(host, n, sha, info, lifts, fail, unlock)
            try:  # the PR's own paths. --no-renames: a moved file names both paths. -z: git does not quote a non-ASCII name. Any failure of this read leaves the list unknown and never holds the merge
                c, names = _m.git(wt, "diff", "--name-only", "--no-renames", "-z", f"{base_ref}...{sha}")
            except (_m.subprocess.TimeoutExpired, OSError):
                c, names = 1, ""
            try:  # the base tip before the merge call: a read of main after a lost reply, or ff_main's fetch, moves origin/<base> onto the merge and would empty the plan's range. Any failure leaves the base unknown and never holds the merge
                tip_c, tip = _m.git(wt, "rev-parse", "--verify", "-q", base_ref + "^{commit}")
            except (_m.subprocess.TimeoutExpired, OSError):
                tip_c, tip = 1, ""
            plan_base = tip.strip() if tip_c == 0 and tip.strip() else None
            host.commit_message = _m.lift_message(lifts)
            _m.require_lock(lock)
            merging = True
            with _m.timed_phase("merge-call"):
                commit, msg = host.merge(n, m["method"], sha)
            merging = False
            if not commit:
                fail("the merge was refused " + _m.REFUSED_CITE + ":\n" + msg)
        except _m.Stop:
            raise
        except (_m.subprocess.TimeoutExpired, OSError, ValueError) as e:  # a read or call that could not run: the merge may or may not have gone through
            unproven("a call after the claim push could not run",
                     (f"The merge of #{n} may have landed. Check the pull request #{n} on GitHub before you rerun merge.\n" if merging else "") + f"{type(e).__name__}: {e}")
        except Exception as e:
            fail(f"unexpected {type(e).__name__} after the claim was pushed: {e}")
        _m.say(_m.MERGED_AS_LINE.format(n=n, commit=commit[:9]))
        code, judge, where_else, root = _m.after_landed(root, m, n, host, info, commit, sha, wt, plan_base, names, c, lock)
    finally:
        if wt:
            _m.drop_worktree(root, tmp, wt)
        if token is not None:  # None: the late-draft path released it before the draft step
            lock.release(base, token)
    return _m.after_lock(root, cfg, n, host, info, commit, judge, where_else, code, pace=(sha, plan_base, getattr(host, "merged_at", None)))

def confirm_merged(root, cfg, n, host, info):
    """`merge N --confirm` on a pull request the merge queue already merged (merge_commit is the queue's commit): the after-merge steps and nothing else, through after_landed and
    after_lock, the PUT path's own. Nothing is claimed, pushed or enqueued; the head's checks are not read, because the group run proved the commit. The base tip before the
    merge is the merge commit's first parent. Departs from refuse_bad_pr, which refuses a pull request that is not OPEN.
    It takes no merge lock: the queue orders the merges, and nothing here reads or writes what that lock guards (the base's records and a claim). What two of these runs must not do at once
    is local to the clone, and after_landed holds the after-merge lock for it."""
    m, base, commit, sha = cfg.get("merge", {}), info["base"], info["merge_commit"], info["head"]
    host.use_memo = False
    tmp = wt = None
    try:
        _m.say(_m.MERGED_BY_QUEUE_LINE.format(n=n, commit=commit[:9]))
        _m.cancel_replaced_runs(host)
        for ref in (f"+refs/heads/{base}:refs/remotes/origin/{base}", f"+refs/pull/{n}/head:refs/remotes/origin/pull/{n}"):  # the head is on the base through the merge commit; the pull ref covers a squash
            c, out = _m.git(root, "fetch", "-q", "origin", ref)
            if c and ref.startswith("+refs/heads/"):
                raise _m.Stop(f"git fetch origin {base} failed, so the after-merge steps cannot read the merge: {out} {_m.UNKNOWN_CITE}")
        c, parent = _m.git(root, "rev-parse", "--verify", "-q", commit + "^1")  # the base tip before the merge: the range the judges read
        plan_base = parent.strip() if c == 0 and parent.strip() else None
        names, c = "", 1
        if _m.git(root, "cat-file", "-e", sha + "^{commit}")[0] == 0:
            with _m.timed_phase("open-head"):
                tmp, wt = _m.add_worktree(root, sha)
            if plan_base:
                try:
                    c, names = _m.git(wt, "diff", "--name-only", "--no-renames", "-z", f"{plan_base}...{sha}")
                except (_m.subprocess.TimeoutExpired, OSError):
                    c, names = 1, ""
        code, judge, where_else, root = _m.after_landed(root, m, n, host, info, commit, sha, wt, plan_base, names, c)
    finally:
        if wt:
            _m.drop_worktree(root, tmp, wt)
    return _m.after_lock(root, cfg, n, host, info, commit, judge, where_else, code, pace=(sha, plan_base, info.get("merged_at")))
