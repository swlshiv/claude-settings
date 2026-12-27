"""The queue family of the merge tool (decision merge-split-by-family): the enqueue under a merge_queue rule, the clash read with the entries ahead, the take-out from the queue, the confirm's queue hint, and the lines they print.

merge/merge.py loads this file at its end, by path, as a new module for each copy of merge.py (`load_family`), so two copies of merge.py hold two copies of this code. It keeps each name here: `name = _q.name`.
Each name that merge.py binds is read here as `_m.<name>` when the code runs, never bound at the top: `_m` is a view of that copy's own globals, set before this file runs. A patch of merge.<name> then reaches this code, and no copy reads another's names.
A name defined here is called here by its own name, so a test patches it as merge._q.<name>; the callers in other files (confirm, run_main) read the rebound merge.<name>.
This file never imports merge: under the guard the merge module is named merge_tool, so that import would load a second copy.
"""
_m = globals()["_m"]  # set by merge.py's load_family before this file runs; read as a global so that a static check sees it bound

QUEUED_LINE = (_m.MERGE_ENQUEUED_LINE + " The merge queue merges the pull request when its group run is green. Run `merge N --confirm` again once it reads MERGED: "
               "that run does the after-merge steps. Nothing waits for the group run.")


def queue_hint(root, host, n, info):
    """Print one line, before the lock, on `merge N --confirm` for a ready pull request (not on `--ready` or `--review-record`: each run of this costs the queue reads below, the REST hour's biggest spend, decision gh-api-budget): how deep the CI queue is and whether N goes alone or a train
    is worth building. One read of the queued run count (Host.queued_runs). An empty queue says N goes alone and reads no ready list; any other depth goes through
    combine_hint with N as `exclude`: N stays in the ready set when it is in the batch set, a ready head with no lane lint yet (only the front PR is left out), and N is read against the others for a clash. A failed read prints one unknown line. A hint only: no verdict, no exit code. A batch integration PR gets none, and a host that
    reads no queue (a scripted one) gets none. A base with a merge_queue rule (Host.queue_rule) gets none and no read for one, because the merge queue batches by itself; a failed rule read does not stop the hint. Under the stamp value "none" no CI is read, so none (decision private-repos-no-ci). Cost: under a merge_queue rule only the rules read, which Host keeps for confirm's own use. With no queue, one `actions/runs` GET, then on a queue that is not empty one ready-list read (reviewed_read, whose comment read starts at most QUEUE_COMMENT_DAYS days back) and combine_hint's reads."""
    if _m.is_integration_pr(info) or not hasattr(host, "queued_runs"):
        return
    if getattr(host, "required", None) == "none":
        return  # no CI run is read under the stamp value none (decision private-repos-no-ci)
    try:
        if getattr(host, "queue_rule", lambda: None)():
            return  # the merge queue batches by itself (decision gh-api-budget)
    except Exception:  # merge.Stop included: an unread rule keeps the hint, and confirm's own read of the rule refuses if it fails again
        pass
    try:
        depth = host.queued_runs()
    except Exception as e:
        _m.say(f"merge: the CI queue depth is unknown: the read failed ({type(e).__name__}), so no batch hint for #{n}.")
        return
    if depth <= 0:
        _m.say(f"merge: the CI queue is empty (0 queued runs), so #{n} goes alone.")
        return
    _m.combine_hint(root, host, trigger=f"the CI queue holds {depth} queued run{'s' if depth != 1 else ''}", exclude={"number": n, "head": info["head"]})

def take_out_refusal(info, h, repo_dir=None):
    """-> why this session may not take `info`'s pull request out of the queue (it is not its own), or None. A lane: lane_own_pr_refusal. A session with a merge role or a cloud
    session id: the body holds its own link (own_session_link). A cloud session with no readable id cannot be shown to own any pull request, so it is refused. A local session with no cloud id is unjudged, as --confirm and --ready leave it."""
    from override import remote_session_id
    if _m.is_cloud() and remote_session_id() is None:
        return "this cloud session's id cannot be read, so it cannot be shown to own this pull request and may not take it out of the queue."
    record = _m.read_merge_record(repo_dir)
    if record and record["role"] == _m.LANE_ROLE:
        return _m.lane_own_pr_refusal(info, h, marking_ready=True, repo_dir=repo_dir)
    if (record or remote_session_id()) and not _m.own_session_link(info.get("body")):
        return "this session did not open this pull request, so it may not take it out of the queue."
    return None

def take_out(n, host, lock, info, session="", repo_dir=None):
    """`merge <pr> --take-out`: take this session's own pull request out of its base's merge queue. -> 0, or Stop (UnknownStop when the removal cannot be read).
    The queue read and the removal run under the merge lock, as an enqueue does, so no enqueue of this tool slips between them.
    An entry that is being built stays in. On a computer those are the first max_entries_to_build entries of the queue; the number is the base's merge_queue rule's, never one of this code's.
    A cloud session has no GraphQL, so it reads no queue order: Host.cloud_dequeue judges the entry and sends the removal by REST."""
    cloud = _m.is_cloud()
    if info["state"] != "OPEN":
        raise _m.Stop(f"the pull request is {info['state']}. Nothing was taken out {_m.QUEUE_CITE}")
    why = take_out_refusal(info, host, repo_dir)
    if why:
        raise _m.Stop(f"{why} {_m.ROLE_CITE}")
    if _m.is_integration_pr(info):
        raise _m.Stop(f"#{n} is a batch integration pull request, and its frozen block holds its lanes. Nothing was taken out {_m.FREEZE_CITE}")
    base = info["base"]
    host.use_memo = False  # each read is fresh (Host.use_memo)
    rule = host.queue_rule()
    if not rule:
        raise _m.Stop(f"{base} has no merge queue, so #{n} is in none. Nothing was taken out {_m.QUEUE_CITE}")
    window = (rule.get("parameters") or {}).get("max_entries_to_build")
    if not cloud and not isinstance(window, int):
        raise _m.Stop(f"the merge_queue rule of {base} holds no max_entries_to_build, so which entries are being built is unknown. Nothing was taken out {_m.QUEUE_CITE}")
    lock.holder = {"pr": n, "branch": info["branch"], "session": session}
    with _m.release_on_signals():
        token = _m.take_merge_lock(lock, base, patient=True, span="removal from the queue (the queue read and the dequeue call)")
        try:
            host.before_wait = getattr(lock, "extend_for", None)
            if not cloud:
                queued = [m for m, _ in host.queue_entries()]  # an UNMERGEABLE entry is left out, which only moves a later one nearer the front
                if n not in queued:
                    raise _m.Stop(f"#{n} is not an entry of the merge queue of {base}, or GitHub marks it {_m.QUEUE_ENTRY_GONE} and drops it itself. Nothing was taken out {_m.QUEUE_CITE}")
                position = queued.index(n) + 1
                if position <= window:
                    raise _m.Stop(f"#{n} is entry {position} of the queue, and the first {window} entries are being built (max_entries_to_build). Nothing was taken out {_m.QUEUE_CITE}")
            ok, why = host.cloud_dequeue(n) if cloud else host.dequeue(n)
            if not ok:
                raise _m.Stop(f"#{n} was not taken out of the merge queue: {why} {_m.QUEUE_CITE}")
        finally:
            host.before_wait = None
            lock.release(base, token)
    _m.say(why or f"merge: #{n} is out of the merge queue of {base}. No pull request was merged.")
    return 0

def queue_section_clash(wt, base_ref, n, sha, entries):
    """-> the refusal text when the head `sha` of #n adds a guard test section file whose number a file that an entry ahead (`entries`, [(number, head sha)], without #n) adds also holds, else "".
    A queue run builds the head onto those entries, and git merges two section files under one number clean, so only a read of the numbers sees the clash. Added files only, read as
    section_names_changed reads them: a renumbering rename is an add of the new name. The head adds no section file: nothing more is read. A read that cannot run (a diff or blob read, an entry head
    the clone lacks, a missing runner) raises UnknownStop, never clear. The free number in the text is one above the highest header among main's section files at `base_ref`, the head's added files and
    every entry's added files. An entry file is skipped only against the head file of the same path: that is the same file, which the head holds because it merged that entry's branch. A different head file with the entry file's number clashes.
    Cost: one `git diff` for the head. Only when the head adds a section file: one `git diff` per entry, one batch blob read for the head's added files and one per entry that adds a section file. Only when a clash is found: one ls-tree and one batch blob read of main's folder. No fetch."""
    import _guard_sections, rule_audit

    def unknown(why, remedy="Run again."):
        return _m.UnknownStop(f"UNKNOWN: the guard test section numbers of the head {sha[:9]} of #{n} and of the merge-queue entries ahead could not be read ({why}), so a clash of section numbers cannot be ruled out {_m.READ_CITE}. "
                           f"{remedy} Nothing was enqueued. {_m.UNKNOWN_CITE}")
    folder = rule_audit.section_dir()
    if not folder:
        raise unknown("the guard runner is missing, does not parse or names no section folder",
                      "Update the merge tool's own install so its guard runner is present and parses, then run again.")
    try:
        mine = _m.section_names_changed(wt, base_ref, sha, folder, "A")
        if not mine:
            return ""
        added = _guard_sections.from_texts(_m.git_blobs(wt, sha, sorted(mine)))
        ahead = []  # (entry number, entry head, [(name, header number, text)])
        for m, head in entries:
            files = _m.section_names_changed(wt, base_ref, head, folder, "A")
            ahead.append((m, head, _guard_sections.from_texts(_m.git_blobs(wt, head, sorted(files))) if files else []))
        clashes = [(name, num, m, head, other) for name, num, _ in added if num is not None  # the same path is the one file (the head took the entry's branch): no clash, and a same-path conflict of bytes is merge-tree's; a different head file with the entry file's number clashes
                   for m, head, files in ahead for other, o, _ in files if o == num and other != name]
        if not clashes:
            return ""
        held = _m.main_sections(wt, base_ref, folder)
    except (OSError, _m.subprocess.TimeoutExpired, ValueError) as e:
        raise unknown(" ".join(str(e).split())[:200])
    free = _guard_sections.next_free(held + added + [f for _, _, files in ahead for f in files])
    lines = [f"section number {num} is on {name}, which the head adds, and on {other}, which #{m} (head {head[:9]}) adds" for name, num, m, head, other in clashes]
    return (f"the head {sha[:9]} of #{n} adds a guard test section file whose number a merge-queue entry ahead of it adds too {_m.SECTION_CLASH_CITE}: " + "; ".join(lines)
            + f". The next free number is {free}. {_m.section_rename_remedy(folder, free)} Nothing was enqueued.")

def carried_entries(wt, base_ref, n, sha, queued):
    """-> (held, unread) for the head `sha` of #n against the merge-queue entries `queued` ([(number, head sha)]). `held` lists each entry whose head is the one merge base of `sha` with
    the line (`base_ref` plus the entries' heads), where `base_ref` lacks that head: GitHub's queue has dropped such pull requests. A head with that commit and a second merge base
    is not held, because the queue has taken one. `unread` holds one line when the read gave no answer (a git error, a missing commit, a shallow clone), never clear.
    Both are empty when `queued` holds #n already. An entry whose head is `sha` is left out.
    Cost: no git start with no other entry. Else one `git merge-base` and one shallow probe; when an entry's head is the one base, one ancestry read more (and its shallow probe when the head is not on `base_ref`); no fetch."""
    import git_reads  # hooks/git_reads.py, the one shallow probe
    others = [(m, head) for m, head in queued if head != sha]
    if not others or any(m == n for m, _ in queued):
        return [], []

    def unknown(entries, why):
        names = ", ".join(f"#{m}" for m, _ in entries)
        return [], [f"{names}: whether the head holds {'its' if len(entries) == 1 else 'their'} commits is unknown ({why})"]
    code, out = _m.sh(["git", "-C", wt, "merge-base", "--all", sha, base_ref, *(head for _, head in others)], stdout_only=True)
    if code not in (0, 1):  # 1: no common commit
        said = [line for line in out.splitlines() if line.startswith("fatal:")] or out.splitlines()
        return unknown(others, f"git exited {code}" + (f": {said[0].strip()[:160]}" if said else ""))
    shallow = git_reads.is_shallow(wt, hang=_m._nowindow.hang_seconds_default())
    if shallow is not False:  # a shallow clone's cut history can hide a base, or show one too many
        return unknown(others, "a shallow clone: run `git fetch --unshallow`" if shallow else "the shallow check did not answer")
    bases = out.split()
    held = [(m, head) for m, head in others if bases == [head]]
    if not held:
        return [], []
    landed, why = _m.ancestry(wt, held[0][1], base_ref)
    if landed is None:
        return unknown(held, why)
    return ([], []) if landed else (held, [])

def queue_clash(host, wt, n, sha, base_ref):
    """-> the refusal text when the head `sha` of #n conflicts, by `git merge-tree`, with the head of a merge-queue entry ahead of it (Host.queue_entries), or adds a guard test section number that
    an entry ahead adds (queue_section_clash, read against `base_ref`), or holds the commits of an unmerged entry ahead (carried_entries), else "". The text names each entry
    and its files; a conflict only in pages the generator writes whole (GENERATED_PAGES) is said to be so, because either side will do. A concept page holds hand text, so it is never said of one. A read that could not run (the queue, a head the
    checkout lacks (the caller fetched the branch heads before the lock), a merge-tree that gave no answer, a section read, a carried-entry read) refuses (READ_CITE, a failed read refuses): it raises Stop, and nothing is enqueued. A clash or a carried entry found by another read is reported first, with the unreadable entries named.
    A cloud session reads the entries by their queue branches and the repo's newest events (Host.cloud_queue_entries), and one line says so when they fill the build window.
    Cost: one GraphQL read (in a cloud session one branch list read, one event read and one pull request read per entry) and one merge-tree per entry; the carried-entry read (carried_entries, its own cost line); for the section read, one `git diff` for the head; only when the head adds a section file, one `git diff` per entry, one blob read for the head's added section files and one per entry that adds a section file; only when a clash is found, one ls-tree and one blob read of main's section folder; no fetch."""
    try:
        queued = getattr(host, "queue_entries", lambda: [])()
        entries = [(m, head) for m, head in queued if m != n]
    except _m.Stop as e:  # an unreadable queue refuses: a clash with an entry ahead cannot be ruled out (READ_CITE)
        raise type(e)(f"cannot read the merge queue, so a clash of #{n} with an entry ahead cannot be ruled out {_m.READ_CITE}. Nothing was enqueued. Run again.\n{e}") from e
    if _m.is_cloud():  # the REST read sees the entries that have a branch and those the newest events name
        window = ((host.queue_rule() or {}).get("parameters") or {}).get("max_entries_to_build")
        if not isinstance(window, int) or len(queued) >= window:
            _m.say(f"merge: the merge queue fills its build window ({len(queued)} entries read), and a cloud session cannot see a later entry that an old event added, so a clash with one, or its commits in this head, is unread.")
    if not entries:
        return ""
    clashes, unread, lost = [], [], set()
    for m, head in entries:
        state, files = _m.conflicting_files(wt, sha, head)
        if state == "conflict":
            clashes.append((m, head, files))
        elif state != "clean":
            unread.append(f"#{m}: {(files[:1] or ['no reason'])[0][:160]}")
            lost.add((m, head))
    held, blind = carried_entries(wt, base_ref, n, sha, [entry for entry in queued if entry not in lost])  # an entry already unread is named once
    unread += blind
    unread_text = f" The clash read is unknown for {'; '.join(unread)}." if unread else ""
    if unread and not clashes and not held:
        raise _m.Stop(f"cannot compare the head {sha[:9]} of #{n} with every merge-queue entry ahead, so a clash or a carried entry cannot be ruled out {_m.READ_CITE}.{unread_text} Nothing was enqueued. Run again.")
    carried = ""
    if held:
        named = ", ".join(f"#{m} (head {head[:9]})" for m, head in held)
        entries_word = "a merge-queue entry ahead of it that has" if len(held) == 1 else "merge-queue entries ahead of it that have"
        carried = (f"the head {sha[:9]} of #{n} holds the commits of {entries_word} not merged: {named}. GitHub's queue has dropped such pull requests with no clear reason.{unread_text} "
                   f"Nothing was enqueued. Run again once {' and '.join(f'#{m}' for m, _ in held)} {'has' if len(held) == 1 else 'have'} merged; the same head can be queued then {_m.QUEUE_CITE}")
    lines = []
    for m, head, files in clashes:
        pages = bool(files) and all(f in _m.GENERATED_PAGES for f in files)
        shown = ", ".join(files[:5]) + (" and more" if len(files) > 5 else "") if files else "no path named"  # cut-ok: the cut is marked by "and more", and a clash refusal names enough files to start on; the pull request holds the whole list
        lines.append(f"#{m} (head {head[:9]}) in {shown}" + (": only generated pages, which hold no hand text, so either side will do" if pages else ""))
    section = queue_section_clash(wt, base_ref, n, sha, entries)
    text = carried
    if lines:
        clash = (f"the head {sha[:9]} of #{n} conflicts with a merge-queue entry ahead of it, so the queue would drop it as UNMERGEABLE: " + "; ".join(lines)
                  + f".{unread_text} Nothing was enqueued. Run again once the entry has merged, and merge the base into the branch first if a conflict is in code {_m.QUEUE_CITE}")
        text = f"{carried}\n{clash}" if carried else clash
    if not text:
        return section
    return f"{text}\n{section}" if section else text

def enqueue_step(host, n, sha, info, lifts, fail, unlock=lambda: None):
    """The merge call under a merge_queue rule: enqueue `sha`, post the lift reasons in one comment, print QUEUED_LINE. -> 0. It never waits for the group run. The caller has read
    the clash with the entries ahead (queue_clash), and `unlock` releases its merge lock before the sweep of replaced runs. A cloud session has no
    GraphQL (HTTP 403, route graphql-gh-api-cloud), so it enqueues by REST (Host.cloud_enqueue); a pull request that is armed there and not seen in the queue is an UnknownStop, never QUEUED_LINE. A refused enqueue goes to `fail`, which reverts a claim this run pushed."""
    def note_lifts():  # no merge commit message carries the reasons: the queue writes it
        body = _m.lift_message(lifts)
        if body:
            try:
                host.post_comment(n, "Checks lifted for the enqueue of this pull request (merge tool):\n\n" + "\n".join(f"- {line}" for line in body.splitlines()))
            except _m.Stop as e:
                _m.say(f"merge: #{n} UNKNOWN: the comment that names the lifted checks was not posted: {e}")
    cloud = _m.is_cloud()
    ok, why = host.cloud_enqueue(n, sha) if cloud else host.enqueue(n, sha)
    if ok is None:
        note_lifts()  # the queue may still merge it on this run's proof
        raise _m.UnknownStop(f"{why} {_m.UNKNOWN_CITE}")
    if not ok:
        fail("the enqueue was refused " + _m.REFUSED_CITE + ":\n" + why + ("\nLeave the enqueue to a session on the owner's computer." if cloud else ""))
    note_lifts()
    _m.say(_m.MERGE_ENQUEUED_AT_LINE.format(n=n, sha=sha[:9]), QUEUED_LINE)
    _m.say_title_line("mq")
    unlock()  # the sweep reads and cancels runs, so no other enqueue waits on it
    _m.cancel_replaced_runs(host)
    return 0

def queue_merged(host, info):
    """True when the pull request reads MERGED with a merge commit and its base has a merge_queue rule: the queue merged it, and a confirm owes the after-merge steps only. With no queue rule a
    MERGED pull request still refuses (refuse_bad_pr). A host that reads no queue rule is False."""
    return bool(info["state"] == "MERGED" and info.get("merge_commit") and getattr(host, "queue_rule", lambda: None)())
