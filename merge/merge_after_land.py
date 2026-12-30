"""The after-land family of the merge tool (decision merge-split-by-family): the local base, the branch cut, afterMerge and the steps after the merge lock is released.

merge/merge.py loads this file at its end, by path, as a new module for each copy of merge.py (`load_family`), so two copies of merge.py hold two copies of this code. It keeps each name here: `name = _al.name`.
Each name that merge.py binds is read here as `_m.<name>` and never imported. `_m` is a view of that copy's own globals, set before this file runs. A patch of merge.<name> then reaches this code, and no copy reads another's names.
A name defined here is called here by its own name, so a test patches it as merge._al.<name>; merge.py's own callers read the rebound merge.<name>.
This file never imports merge: under the guard the merge module is named merge_tool, so that import would load a second copy.
"""
_m = globals()["_m"]  # set by merge.py's load_family before this file runs; read as a global so that a static check sees it bound

def holder(root, branch):
    path = None
    for line in _m.git(root, "worktree", "list", "--porcelain")[1].splitlines():
        if line.startswith("worktree "):
            path = line[9:].strip()
        elif line.strip() == f"branch refs/heads/{branch}":
            return path
    return None

def ff_main(root, base, commit):
    """Move the local base branch onto `commit`, a commit that origin holds."""
    c, out = _m.git(root, "fetch", "-q", "origin")
    if c:
        raise _m.Stop("git fetch origin failed, so the local main cannot be moved: " + out)
    on_origin = _m.ancestor(root, commit, f"refs/remotes/origin/{base}")
    if on_origin is None:
        raise _m.Stop(f"cannot read whether {commit[:9]} is on origin/{base}: this clone is shallow or git could not tell. "
                   "Nothing was moved. Run `git fetch --unshallow` and run again. " + _m.UNKNOWN_CITE)
    if not on_origin:
        raise _m.Stop(f"{commit[:9]} is not on origin/{base}. Nothing was moved.")
    held = _m.ancestor(root, commit, f"refs/heads/{base}")  # True when an after-merge run of a later merge moved the local base past this commit already
    tree = holder(root, base)
    if tree:
        if _m.git(tree, "rev-parse", "--abbrev-ref", "HEAD")[1] != base:
            raise _m.Stop(f"{tree} is not on {base}. Nothing was moved.")
        c, out = _m.git(tree, "merge", "-q", "--ff-only", commit)
    else:
        c, out = _m.git(root, "fetch", "-q", "origin", f"{base}:{base}")
    if c:
        # Drop git's advice lines (commit, stash, move, remove): they name the forbidden way out.
        kept = "\n".join(l for l in out.splitlines() if not l.startswith(("Please ", "Aborting")))
        where = _m.os.path.realpath(tree or root)
        raise _m.Stop(f"the local main did not move in {where}. {kept}\nFast-forward {base} there by hand.")
    _m.say(f"merge: local {base} " + ("already holds" if held else "is at") + f" {commit[:9]}.")

def _keep_words(reason):
    """The sweep's keep reason in plain words for the `kept here` line."""
    if reason.startswith("dirty"):
        return "dirty: it has uncommitted changes."
    if reason.startswith(("unmerged", "unpushed")):
        return "its HEAD is not in the merged head, so it holds local-only commits."
    if reason.startswith("locked"):
        return "the worktree has a lock (" + reason + ")."
    if reason.startswith("live-session"):
        return "a live Claude session works in it."
    if reason.startswith("process-inside"):
        return "a process runs inside it (" + reason + ")."
    if reason.startswith("unreadable"):
        return "a read on it failed, so it is not judged removable."
    return reason + "."

@_m.outside_hook_reads
def remove_held_tree(root, branch, held, merged):
    """Remove the one worktree `held` that holds `branch`, by the janitor sweep's fast path
    (janitor/sweep.py `decide_worktree`, `remove_worktree`): one home for what may go, no --force.
    -> True when the tree is gone and the caller may delete the branch; False when it stays, after one
    `kept here` line. The caller's cwd inside the tree, a primary checkout and any failed read keep it."""
    def keep(why):
        _m.say(f"merge: {branch} kept here: {why}")
        return False
    try:
        here, tree = _m.os.path.realpath(_m.os.getcwd()), _m.os.path.realpath(held)
        if here == tree or here.startswith(tree + _m.os.sep):
            return keep(f"the current directory (cwd) is inside {held}.")
        _m.sys.path.insert(0, _m.os.path.join(_m.os.path.dirname(_m.os.path.abspath(__file__)), "..", "janitor"))
        import sweep  # janitor/sweep.py: the one home of the worktree keep rule and the removal
        entry = next((e for e in sweep.parse_worktree_list(root) or [] if _m.os.path.realpath(e["path"]) == tree), None)
        if entry is None:
            return keep(f"checked out in {held}, whose entry could not be read.")
        if sweep._is_primary_checkout(held) is not False:
            return keep(f"checked out in {held}, the primary checkout or a tree not proven linked.")
        batch = sweep.merged_batch(root, merged)
        if batch is None:
            return keep(f"checked out in {held}; which commits are merged could not be read.")
        decision = sweep.decide_worktree(root, entry, attended=True, fast=True, batch=batch)
        if decision["action"] != "reap":
            return keep(_keep_words(decision["reason"]))
        sweep.remove_worktree(root, held, decision)
        if decision.get("error") or _m.os.path.exists(held):
            return keep("it could not be removed: " + str(decision.get("error", "the folder is still there")))
    except Exception as e:  # any failed import or read keeps the tree; the merge is done
        return keep(f"checked out in {held}; the janitor read failed ({type(e).__name__}: {e}).")
    _m.say(f"merge: worktree {held} removed.")
    return True

def cut_branch(root, branch, merged, holders=()):
    """Delete the head branch on origin, and here unless it has local-only commits (its tip must be an
    ancestor of `merged`, the head that merged). A worktree that holds the branch goes first when the
    janitor sweep's fast path judges it removable (`remove_held_tree`); otherwise it stays, with one
    line why. Never fails the merge. -> the folder to run from afterwards (`cut_local`): the cut may remove `root`, the worktree this run
    acts in. Each of `holders` (the host and the lock) whose folder the cut removed is moved there too. No path is compared: Windows spells one
    folder several ways, and a folder that is gone cannot be resolved to one spelling."""
    c, out = _m.git(root, "push", "-q", "origin", "--delete", branch)
    # A gone remote ref is a deleted branch: the repo may set delete_branch_on_merge. A push that failed with another text may have lost a race to a second run
    # that deleted the branch first (the server refuses the delete of a ref that went between the advertisement and the update): one read of origin tells.
    gone = c and "remote ref does not exist" in out
    if c and not gone:
        rc, listed = _m.git(root, "ls-remote", "--heads", "origin", f"refs/heads/{branch}")
        gone = rc == 0 and not listed.strip()
    _m.say(f"merge: origin/{branch}: " + ("deleted." if not c else "already deleted." if gone else "not deleted: " + (out.splitlines() or ["?"])[-1]))
    new = cut_local(root, branch, merged)
    if new != root:
        for held_by in holders:
            for attr in ("cwd", "root"):  # Host and GhLock run `gh` in cwd; GitLock runs git in root
                folder = getattr(held_by, attr, None)
                if isinstance(folder, str) and not _m.os.path.isdir(folder):
                    setattr(held_by, attr, new)
    return new

def cut_local(root, branch, merged):
    """The local half of a branch's cleanup, for the PR's branch: a worktree that holds it goes
    first when the janitor sweep's fast path judges it removable (`remove_held_tree`), else the branch stays (that
    function prints why). The branch is deleted only when its tip is an ancestor of `merged`; a tip outside it holds
    local-only commits. No --force. A branch that is not here is a no-op. -> the folder to run from afterwards: `root` while it stands, else the clone's
    main worktree (read before the cut) when that stands, else `root` again, so each later step reports what it cannot do."""
    if _m.git(root, "rev-parse", "-q", "--verify", f"refs/heads/{branch}")[0]:
        return root
    held = holder(root, branch)
    if held:
        first = _m.git(root, "worktree", "list", "--porcelain")[1].partition("\n")[0]  # the main worktree is listed first
        main = first.removeprefix("worktree ").strip()
        home = main if main and _m.os.path.isdir(main) else root
        removed = remove_held_tree(home, branch, held, merged)  # from `home`: Windows refuses a removal by a git that stands in the tree
        if not _m.os.path.isdir(root):  # also after a removal that reported an error with the folder already gone
            root = home
        if not removed:
            return root
    inside = _m.ancestor(root, f"refs/heads/{branch}", merged)
    if inside is None:
        _m.say(f"merge: {branch} kept here: git could not tell whether its tip is in the merged head {merged[:9]} "
            "(a shallow clone cuts the history: run `git fetch --unshallow`).")
    elif not inside:
        _m.say(f"merge: {branch} kept here: its tip is not in the merged head {merged[:9]}, so it holds local-only commits.")
    else:
        c, out = _m.git(root, "branch", "-D", branch)
        _m.say(f"merge: {branch} here: " + ("deleted." if not c else "not deleted: " + out))
    return root

def after_merge(root, cmds):
    """Run each command. True when every one passed. A failure never undoes the merge."""
    ok = True
    for cmd in cmds:
        try:
            # nowindow: the afterMerge command prints on the caller's terminal; the wrapper's no-window flag could hide that output
            c = _m.subprocess.run([_m.resolve_program("bash"), "-c", cmd], cwd=root).returncode
        except OSError as e:  # no Git Bash: resolve_program names a path that holds no file. The merge has landed, so this reads as a failed command, never a traceback
            c = 127
            _m.say(f"merge: afterMerge could not start bash ({type(e).__name__}: {e})")
        _m.say(f"merge: afterMerge `{cmd}`: " + ("done." if not c else f"FAILED (exit {c}). The merge landed and stays."))
        ok = ok and not c
    return ok

def finish_after_merge(root, base, cmds):
    """The one command that does what a skipped after-merge run left: the configured afterMerge, run from the clone root as after_merge runs it. merge/install_from_main.sh fast-forwards the
    local base before it installs, so alone it finishes both steps; another afterMerge may not move the base, hence the last clause."""
    if not cmds:
        return f"No afterMerge is set, so only the local {base} is behind: fast-forward it there."
    return f"Run `cd {_m.shlex.quote(_m.os.path.abspath(root))} && {' && '.join(cmds)}` to finish it (merge/install_from_main.sh fast-forwards {base} itself; with another afterMerge, fast-forward {base} first)."

@_m.contextlib.contextmanager
def after_merge_lock(root, wait=None):
    """Hold this clone's after-merge lock (the file `merge-after-merge.lock` in its git common dir) for the body, which moves the local base and runs afterMerge.
    Yields True with the lock held, False when it stayed held for `wait` s (the body then does none of it). An unreadable git dir yields True with no lock and says so: the
    install keeps its own lock (merge/install_from_main.sh), so the run is no worse than before this lock. Per clone, because the local base is the clone's.
    The lock is janitor/agent_end_reap's `_log_lock`: of the repo's flock helpers (hooks/guard_core, hooks/ci_wake and hooks/compile_queue hold the others) it is the one that takes any path (it names a log, but locks `<path>.lock`) and a deadline of the caller's, and raises LogWaitTimeout when that passes; `wait` sets the deadline. The OS drops the lock when the run dies."""
    wait = _m.lock_limit("AFTER_MERGE_LOCK_WAIT_SECONDS") if wait is None else wait
    c, common = _m.git(root, "rev-parse", "--path-format=absolute", "--git-common-dir")
    if c or not common.strip():
        _m.say("merge: the git dir of this clone cannot be read, so the after-merge steps run with no lock.")
        yield True
        return
    janitor = _m.os.path.join(_m.os.path.dirname(_m.os.path.abspath(__file__)), "..", "janitor")
    if janitor not in _m.sys.path:
        _m.sys.path.insert(0, janitor)
    import agent_end_reap  # janitor/agent_end_reap.py: its module-level imports are the janitor's and the hooks' own
    path = _m.os.path.join(common.strip(), "merge-after-merge")
    with _m.contextlib.ExitStack() as stack:
        with _m.timed_phase("after-merge-lock"):  # the wait only: the body that holds the lock times its own steps
            try:
                try:
                    stack.enter_context(agent_end_reap._log_lock(path, _m.time.monotonic()))  # one try, no wait: a free lock says nothing
                except agent_end_reap.LogWaitTimeout:
                    _m.say(f"merge: another after-merge run holds this clone's local base and afterMerge. Waiting up to {wait} s for its turn.")
                    stack.enter_context(agent_end_reap._log_lock(path, _m.time.monotonic() + wait))
                got = True
            except agent_end_reap.LogWaitTimeout:
                got = False
            except OSError as e:  # the lock file cannot be opened: the merge has landed, so go on with no lock, as for an unreadable git dir
                _m.say(f"merge: the after-merge lock cannot be opened ({e}), so the after-merge steps run with no lock.")
                got = True
        yield got

def page_is_hosted(root):
    """True when `root`'s page mark says it switched to the hosted page (lint/layout.py hosted_page): no one republishes its
    frozen claude.ai page."""
    lint = _m.os.path.join(_m.os.path.dirname(_m.os.path.abspath(__file__)), "..", "lint")
    if lint not in _m.sys.path:
        _m.sys.path.insert(0, lint)
    import layout
    return layout.hosted_page(root) is not None

def after_landed(root, m, n, host, info, commit, sha, wt, plan_base, names, c, lock=None):
    """The after-merge steps, under the lock, once the pull request is merged as `commit`: labels, the page line, the local base, afterMerge, the branch cut, and the plans of the
    two judges (their model calls run after the lock's release). The one home of those steps: the PUT path of confirm and confirm_merged (a pull request the merge queue merged) both call it.
    `sha` is the head that merged, `wt` a worktree at it (None when the head cannot be had), `plan_base` the base tip before the merge or None, `names` and `c` the changed-path read
    (`git diff --name-only -z`, exit code). `lock` is the merge lock the PUT path still holds (None for a queue-merged pull request, which takes none): it is extended before the wait for the after-merge lock. -> (exit code, prose judge plan, where-else plan, the folder to run from: the branch cut may remove `root`). The merge landed either way, so a failed step is reported and never undoes it."""
    base, branch = info["base"], info["branch"]
    _m.sync_type_labels(host, n, info)  # after the merge: a refused label write prints one UNKNOWN line and never undoes it
    if c != 0:  # report-only: an unread file list says UNKNOWN, never silence
        _m.say(f"merge: #{n} UNKNOWN: the changed paths could not be read, so whether {_m.PAGE_FILE} changed is unknown.")
    elif _m.PAGE_FILE in names.split("\0") and not page_is_hosted(root):
        _m.say(f'merge: #{n} changes {_m.PAGE_FILE}: each repo\'s page writer republishes its own waiting page. If this session is that writer, republish only this repo\'s page now (skill waiting-page, "Update a repo\'s pages"), and put "republished: <pages>" or a reason in the report.')
    ok = True
    wait = _m.lock_limit("AFTER_MERGE_LOCK_WAIT_SECONDS")
    try:  # the wait below can last this long inside the merge lock, so the lock covers it first, as before an undo check
        _m.extend_lock(lock, wait)
    except _m.NetStop as e:  # the merge has landed, so the run goes on: it waits for no other run on a merge lock that could expire (one try, no wait)
        _m.say(f"merge: the merge landed. {e}\nmerge: this run tries the after-merge lock once and does not wait for it.")
        wait = 0  # time-pinned-ok: zero is one try with no wait, not a limit
    with after_merge_lock(root, wait) as got:  # the local base and afterMerge (the install) are one clone's: a second run waits its turn, then finds the base already moved and the install current
        if got:
            try:
                with _m.timed_phase("local-base"):
                    ff_main(root, base, commit)
            except _m.Stop as e:  # the merge landed: report, go on, exit non-zero at the end
                _m.say(f"merge: the merge landed. The local {base} did not move: {e}")
                ok = False
            if m.get("afterMerge"):
                with _m.timed_phase("install"):
                    ok = after_merge(root, m["afterMerge"]) and ok
        else:
            _m.say(f"merge: the merge landed. Another after-merge run on this clone held the local {base} and afterMerge for {wait} s, so this run did neither. {finish_after_merge(root, base, m.get('afterMerge', []))}")
            ok = False
    _m.give_back_pr_lease(root, n, info, commit, sha)  # before the branch cut, which may remove the worktree this run acts in
    if m.get("deleteBranch"):  # the pull request's own branch only: a branch its head merged is another lane's, and stays
        with _m.timed_phase("branch-delete"):
            root = cut_branch(root, branch, sha, (host, lock))
    judge = _m.prose_judge_plan(wt, sha, plan_base, names if c == 0 else None, n)  # report-only: the merge has landed, whatever it says; the model calls wait for the lock's release. Last, so an interrupt in the tree read leaves the ff, afterMerge and the cuts done. `wt` is detached, so no cut removes it
    where_else = _m.where_else_plan(wt, sha, plan_base, names if c == 0 else None, n)  # report-only, like the prose judge: one more model call, after the lock's release, when the range lands a ruling, rule or guard
    code = 0 if ok else 1  # the merge landed either way; a failed ff or afterMerge exits non-zero
    if ok:
        _m.say_title_line("fin")
    return code, judge, where_else, root

JUDGE_FLAGS_MARKER = "<!-- merge-flags -->"  # opens the comment that keeps a merge's judge report on its pull request

def save_judge_flags(host, n, report):
    """Post the judges' `report` as one comment on merged pull request n, so the flags outlive the run's printed output and each pull request carries its own
    (decision claims-carry-backing, Model judge at merge; owner, 08:47 CST Dec 17, 2026). Cost: one POST per merge whose report is not empty, none otherwise.
    The merge has landed, so a post that cannot run prints one line and never moves the exit code."""
    try:
        host.post_comment(n, "\n".join([JUDGE_FLAGS_MARKER, *report]))
    except (_m.Stop, _m.subprocess.TimeoutExpired, OSError) as e:
        _m.say(f"merge: #{n} judge flags not saved: {' '.join(str(e).split())[:200]}")

def after_lock(root, cfg, n, host, info, commit, judge, where_else, code, pace=None):
    """The steps after the merge lock is released, for a pull request merged as `commit`: close an integration PR's lanes, the judges' model calls with the four pace lines and the safe sweep beside them, then the judges' report. -> the exit code.
    confirm and confirm_merged call it, so the PUT path and the queue's merge end the same way. `pace` is (the head that merged, the base tip before the merge or None, the pull request's merged_at or None)."""
    if _m.is_integration_pr(info):  # lock released; the merge has landed, so a refused comment or close prints and exits non-zero, and never undoes it
        code = _m.close_members_landed(host, n, info, commit) or code
    checks = (("prose-judge", _m.prose_judge_run, judge), ("where-else", _m.where_else_run, where_else))
    lines, raised, threads = [[], []], [], []

    def check(slot, name, run, plan):
        try:
            with _m.timed_phase(name):
                lines[slot] = run(plan, n)
        except Exception as e:  # report-only: the other check, the pace lines, the sweep and the exit code stand
            lines[slot] = [f"merge: #{n} {name} UNKNOWN: it could not run ({type(e).__name__}: {' '.join(str(e).split())[:200]})."]
        except BaseException as e:  # an interrupt: raised again on the main thread after the join, so it ends the run
            raised.append(e)

    # Each check is a model call of up to minutes, with the lock released, on a thread of its own: the pace lines and the sweep run while they wait.
    # A check reads only its plan, built under the lock, so the sweep can remove nothing it reads.
    try:
        for slot, (name, run, plan) in enumerate(checks):
            if plan:
                thread = _m.threading.Thread(target=check, args=(slot, name, run, plan), name=name)
                thread.start()
                threads.append(thread)
        if pace is not None:  # report-only: the session copies these lines into its after-merge report (decision pace-numbers-reader). Never moves the exit code
            with _m.timed_phase("pace"):
                _m.say(*_m.pace_lines(root, *pace))
        with _m.timed_phase("safe-sweep"):
            _m.run_safe_sweep(root)  # the lint worktree and the lock are gone, so the sweep cannot take a tree this merge still reads. A failed sweep never changes the exit code
    finally:
        for thread in threads:
            thread.join()
    if raised:
        raise raised[0]
    report = lines[0] + lines[1]
    if report:
        _m.say(*report)
        save_judge_flags(host, n, report)
    return code
