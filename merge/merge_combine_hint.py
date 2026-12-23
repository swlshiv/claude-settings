"""The combine hint family of the merge tool (decision merge-split-by-family): the line a lane lint prints when several ready pull requests could merge as one batch, and the reads behind it.

merge/merge.py loads this file at its end, by path, as a new module for each copy of merge.py (`load_family`), so two copies of merge.py hold two copies of this code. It keeps each name here: `name = _ch.name`.
Each name that merge.py binds is read here as `_m.<name>` and never imported. `_m` is a view of that copy's own globals, set before this file runs. A patch of merge.<name> then reaches this code, and no copy reads another's names.
A name defined here is called here by its own name, so a test patches it as merge._ch.<name>; merge.py's own callers read the rebound merge.<name>.
This file never imports merge: under the guard the merge module is named merge_tool, so that import would load a second copy.
"""
_m = globals()["_m"]  # set by merge.py's load_family before this file runs; read as a global so that a static check sees it bound

QUEUE_COMMENT_DAYS = 7  # time-pinned-ok: the window only sets how far back the advisory queue hint reads, and no merge check reads it; the queue hint reads no review record or lint comment older than this (comment_floor)

@_m.contextlib.contextmanager
def hint_read(h, days):
    """Inside the block, reviewed_read on host `h` is the queue hint's read: its comment read starts at most `days` days back (comment_floor), and it reads no CI column and no label event (its lines are not printed and it judges no age, so each ready head's run list and each label's events stay unread). Set on the host as bulk_reads sets a mode."""
    before = getattr(h, "hint_days", None)
    h.hint_days = days
    try:
        yield h
    finally:
        h.hint_days = before

def integration_carriers(pulls):
    """-> {lane number: the lowest open integration PR whose freeze block carries it and has not dropped it}, read from the bodies of `pulls` alone (no call). The one home: reviewed_read
    gives a ready head `in #N` by it, and ready_batch_numbers keeps a carried draft out of the set by it."""
    carried = {}
    for d in sorted(pulls, key=lambda d: d["number"]):
        ref = (d.get("head") or {}).get("ref")  # a pull list with no head ref (a hint's stand-in) carries nothing
        if ref and _m.is_integration_pr({"branch": ref, "body": d.get("body") or ""}):
            block = _m.parse_freeze(d.get("body") or "")
            for lane in block["lanes"]:
                if lane not in block["dropped"] and lane != d["number"]:
                    carried.setdefault(lane, d["number"])
    return carried

def ready_batch_numbers(rows, pulls):
    """-> the numbers, in order, of the heads combine_hint names as a batch, on a pull whose base ref is main (a stacked row would carry its base branch into main; a row
    with no pull stays). Two kinds are members (decision session-tiers, item 2). A ready head with no proof yet: act `lane lint`, whose lint is not yet run (a row's `lint` is none or
    absent: a lint FAIL is no member, and an unreadable lint is unknown, so it goes alone). A reviewed draft whose row shows a lint PASS (lint `pass`, with the head that PASS names, `lintHead`):
    reviewed_read gives a draft that row only for a PASS that holds for its current head, read by lint_state or carried to it by lint_carried, so a draft with no PASS, a FAIL,
    an unreadable lint or a PASS on an older head that does not carry is no member. A ready head with a proof, act `batch` (a lane-lint PASS or a green rollup), merges alone (stamp first-proof, decision
    merge-needs-current-base), so it is no member. A draft that an open integration PR carries (integration_carriers) is no member either, as a ready head it carries reads `in #N`. The lowest number is the front PR, which merges alone: the caller drops it. The one home: combine_hint and combine_train.own_rows read it."""
    stacked = {d["number"] for d in pulls if d["base"]["ref"] != "main"}
    drafts = {d["number"] for d in pulls if d.get("draft")}
    carried = integration_carriers(pulls)
    def member(r):
        if r["number"] in stacked:
            return False
        if r["act"] == "lane lint":
            return r.get("lint") in (None, "none")
        return r["number"] in drafts and r["number"] not in carried and r.get("lint") == "pass" and bool(r.get("lintHead"))
    return sorted(r["number"] for r in rows if member(r))

def clashing_members(root, pulls, others, mine):
    """-> (clashes, unknown, why): the (number, files) of each PR in `others` whose head conflicts, by `git merge-tree`, with the head `mine`; the numbers whose clash
    read git could not make (a merge-tree answer of unknown, which a head the clone still lacks after a failed fetch gives); and one line of why, the fetch's when it failed,
    else the first merge-tree's. A PR whose head the clone lacks is fetched once (fetch_branch_heads). An unreadable pair is never a clash and never clean: the caller says
    the clash read is unknown. Cost: at most one fetch and one merge_tree per member."""
    heads = {d["number"]: d["head"]["sha"] for d in pulls}
    why = ""
    if _m.missing_commits(root, *[heads[m] for m in others if m in heads], mine):
        code, out = _m.fetch_branch_heads(root)
        if code:
            why = f"git fetch exited {code}: {(out.strip().splitlines() or ['no output'])[0][:120]}"
    clashes, unknown = [], []
    for m in others:
        if m in heads:
            state, files = _m.conflicting_files(root, mine, heads[m])
            if state == "conflict":
                clashes.append((m, files))
            elif state != "clean":
                unknown.append(m)
                why = why or f"{(files[:1] or ['no reason'])[0][:120]}"
    return clashes, unknown, why

def combine_hint(root, host, trigger=None, exclude=None):
    """Print one line when a batch could skip a wait: the ready PRs whose records pass, and the command that builds a train from them, so a lane
    does not wait on a queue the batch could skip (decision session-tiers, merge alone or combine). The set is: the ready heads with no proof yet, rows whose act is `lane lint` on a main base, and the reviewed drafts with a lint PASS on their current head (ready_batch_numbers), the lowest number, the front PR, which merges alone, left out.
    No count decides: combine_train.batch_verdict judges the set
    on the measures combine_train.read_measures reads (decision session-tiers, item 2), and every line prints its reason. When it folds, the members whose queued head has a failed
    job or unreadable runs are left out of the set (Host.batch_member_runs, the build's call), each named on a line of its own before the names line, and the verdict is made again
    on what is left. Only a fold gets the build command. Never stops a lint: a read that fails prints one line saying so.
    `trigger` None: the trigger is another lane lint of this clone, running. Or `trigger` is the caller's own words for why it asks (queue_hint's CI
    queue depth) and `exclude` is the info row of the pull request under merge: its head is read against every other ready PR, a clash is named, and a clash
    read git could not make adds one sentence saying the clash read is unknown. The command is the `--own` build command,
    which batches only the session's own pull requests (decision session-tiers). A member that can join no batch (combine_train.not_free: carried by an
    open integration PR, a queued batch, or inside the queue's window) is left out by name, as a failed job's is. Cost: read_measures' reads but the open pull list, which is
    the one reviewed_read gave (four host reads, the base's rules and, under a merge_queue rule, one GraphQL read), and on a fold Host.batch_member_runs per ready member."""
    if trigger is None:
        pids = _m.other_lane_lint_pids(root)
        if not pids:
            return
        who = f"another lane lint is running (pid {', '.join(map(str, sorted(pids)))})"
    else:
        who = trigger
    tool = _m.os.path.join(_m.os.path.dirname(_m.os.path.abspath(__file__)), "combine_train.py")
    verdict = None
    try:
        rows, left_out = [], []
        with hint_read(host, QUEUE_COMMENT_DAYS if trigger is not None else None):  # the queue hint is a hint: it reads the last week of comments, not every comment since the oldest open PR
            _lines, pulls, _totals = _m.reviewed_read(host, None, ledger=rows)
        every = _m.ready_batch_numbers(rows, pulls)
        lane_lints = {r["number"] for r in rows if r["act"] == "lane lint"}  # the members that hold no proof yet; a reviewed draft in the set holds its lint PASS

        def proof_members(numbers):
            return [{"number": n, "proof": n not in lane_lints} for n in numbers]
        ready = every[1:]
        if _m.os.path.isfile(tool):
            _m.sys.modules.setdefault("merge", _m.sys.modules[_m.__name__])  # run as a script, combine_train's `import merge` must find this module, not load a second copy
            if _m.os.path.dirname(tool) not in _m.sys.path:
                _m.sys.path.insert(0, _m.os.path.dirname(tool))
            import combine_train  # lazy: the verdict's one home, which imports this module
            if len(ready) < 2:  # one member is no batch: no host read is made for it (the build says the same, combine_train.build)
                verdict = combine_train.BatchVerdict(False, f"{len(ready)} ready heads with no proof yet, fewer than two, so there is no train to build")
            else:
                host.open_in_hand = pulls  # read_holds takes the list the names come from, so the hint adds no second read of it
                try:
                    measures = combine_train.read_measures(host)
                finally:
                    host.open_in_hand = None
                verdict = combine_train.batch_verdict(proof_members(ready), measures)
                if not combine_train.unread(measures):  # an unread input frees nothing: the verdict already sends every member alone
                    held = [(n, combine_train.not_free(n, measures)) for n in ready]
                    left_out = [(n, why, False) for n, why in held if why]
                    if left_out:
                        ready = [n for n, why in held if not why]
                        verdict = combine_train.batch_verdict(proof_members(ready), measures)
            if verdict.fold:  # under a fold no run is read; the build drops a member by the same call
                ready, runs_left = host.batch_member_runs(ready, {d["number"]: d["head"]["sha"] for d in pulls})
                left_out += runs_left
                verdict = combine_train.batch_verdict(proof_members(ready), measures)
        clashes, unknown, why = clashing_members(root, pulls, [m for m in every if m != exclude["number"]], exclude["head"]) if exclude else ([], [], "")
    except Exception as e:  # a hint is never a verdict: an unreadable list is reported as unknown
        _m.say(f"merge: {who}. The ready PRs with passing records are unknown: the read failed ({type(e).__name__}), so no combine hint. Run `merge --reviewed`.")
        return
    for n, detail, _unknown in left_out:  # the build names each of these too; a reader who sees #N missing from the names line learns why
        _m.say(f"merge: {who}. #{n} is left out of the combine: {detail}")
    names = ", ".join(f"#{n}" for n in ready) or "none"
    clash = "".join(f" #{m} clashes with this pull request ({', '.join(files[:3]) or 'no path named'}), so it cannot join a train with it." for m, files in clashes)
    if unknown:
        clash += f" The clash read is unknown for {', '.join(f'#{m}' for m in unknown)} ({why}), so a clash with this pull request is not ruled out."
    alone = f" PR {exclude['number']} itself goes alone." if exclude else ""
    if verdict is None:
        _m.say(f"merge: {who}. Ready PRs with passing records: {names}. This checkout has no combine command.{clash}")
    elif not verdict.fold:
        _m.say(f"merge: {who}. Ready PRs with passing records ({len(ready)}): {names}. They merge alone and no train is built: {verdict.reason}.{alone}{clash}")
    else:
        _m.say(f"merge: {who}. {len(ready)} ready PRs with passing records ({names}) could merge as one train: {verdict.reason}. "
            f"To batch only the PRs this session opened, run: python3 {tool} --root {root} --build --name <name> --own <your PR numbers> (decision session-tiers).{clash}")
