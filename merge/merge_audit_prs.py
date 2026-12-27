"""The audit and status-label family of the merge tool (decision merge-split-by-family): `merge --audit-prs`, the type labels, the status-label sweep, and the code only they call.

merge/merge.py loads this file at its end, by path, as a new module for each copy of merge.py (`load_family`), so two copies of merge.py hold two copies of this code. It keeps each name here: `name = _ap.name`.
Each name that merge.py binds is read here as `_m.<name>` when the code runs: `_m` is a view of that copy's own globals, set before this file runs. A patch of merge.<name> then reaches this code, and no copy reads another's names. STATUS_WHY alone reads the status label names when this file loads.
A name defined here is read here by its own name, so a test patches it as merge._ap.<name> (STATUS_WRITE_OPEN, the write gate); merge.py's own callers (draft_step, after_landed, run_main) read the rebound merge.<name>.
This file never imports merge: under the guard the merge module is named merge_tool, so that import would load a second copy.
"""
_m = globals()["_m"]  # set by merge.py's load_family before this file runs; read as a global so that a static check sees it bound

TYPE_LABELS = ("type:docs", "type:screens", "type:plumbing")  # the only labels the type sync reads or writes; hold and batch labels (PR_HOLD_LABELS, PR_BATCH_LABEL) are never touched
TYPE_DOCS, TYPE_SCREENS, TYPE_PLUMBING = TYPE_LABELS

def pr_types(paths):
    """-> the set of type labels of one diff's `paths` (decision pr-ledger): type:docs for a path is_doc reads as a doc, type:screens for a path with a SCREEN_SUFFIXES
    suffix, type:plumbing for any other path. A diff may hold several types; an empty diff holds none. Pure: it reads no file."""
    types = set()
    for p in paths:
        types.add(TYPE_DOCS if _m.is_doc(p) else TYPE_SCREENS if _m.os.path.splitext(p)[1].lower() in _m.SCREEN_SUFFIXES else TYPE_PLUMBING)
    return types

def apply_label_diff(host, n, add, remove):
    """Write a label change to pull request `n`: one write adds the names in `add`, one write removes each name in `remove`; no write for an empty side. The one home of
    the add and remove calls that sync_type_labels and the status sweep (audit_status_labels) share; a failed write raises Stop, and the caller says so."""
    if add:
        host.add_labels(n, add)
    for x in remove:
        host.remove_label(n, x)

def sync_type_labels(host, n, info):
    """The label sync of `merge --ready` and `merge --confirm`: make the type labels of pull request `n` (info["labels"], from the read the run already holds) match
    its diff's types, diff only. One write adds the missing ones, one write removes each stale one; no write when they match. It reads the diff's paths
    (host.pr_paths, one paged read of pulls/<n>/files) and touches no label outside TYPE_LABELS. A failed read or write prints one UNKNOWN line and the run goes on:
    a label is never a reason to stop a ready mark or a merge. A write clears Host's GET memo, so a caller runs it after its last memoised read."""
    try:
        changed = info.get("changed_files")
        paths = host.pr_paths(n, changed)
        want, have = pr_types(paths), set(info.get("labels") or [])
        apply_label_diff(host, n, [x for x in TYPE_LABELS if x in want and x not in have], [x for x in TYPE_LABELS if x in have and x not in want])
    except (_m.Stop, OSError, _m.subprocess.TimeoutExpired, ValueError) as e:
        _m.say(f"merge: #{n} UNKNOWN: the type labels were not synced: {' '.join(str(e).split())[:300]}. The run goes on.")

REPLACED_SINCE = "2026-11-14T04:01:58Z"  # the commit date of REPLACED_MARKER's first appearance: no pointer comment is older, so the audit's comment read starts here
STATUS_SINCE = REPLACED_SINCE  # the status sweep's default date floor (the --since flag sets another): a pull request with every time before it gets no row, and the closed-PR pointer read starts here
STATUS_LABEL_CITE = "(decision pr-ledger, the status labels are set by one rule, and the sweep writes none until the owner opens it)"
STATUS_WRITE_OPEN = False  # stays False: the owner's answer to question 37 (PRs closed before Nov 14; 08:52 CST Dec 2, 2026) leaves them unknown for now; read at call time, and --write is refused while it is False. 36 answered: no label comes from an idle time (owner, 08:52 CST Dec 2, 2026)
STATUS_WRITE_HELD = ("the status label write is not open: owner question 37 (the PRs closed before Nov 14) was answered at 08:52 CST Dec 2, and that answer keeps the gate closed. "
                     "The dry run still works. " + STATUS_LABEL_CITE)

def audit_pulls(h):
    """-> (pulls, merged): every pull request in any state, as one paged list read (one call per 100), and {number: whether it merged} for each one that is not open. A list
    row with no merged_at is read singly (pulls/N). The read of audit_type_labels and audit_status_labels; both run it inside bulk_reads."""
    pulls = h.pages("pulls", fields={"state": "all"})
    merged = {d["number"]: bool(d["merged_at"]) if "merged_at" in d else h.read_pr(d["number"])["state"] == "MERGED" for d in pulls if d["state"] != "open"}
    return pulls, merged

def audit_type_labels(h):
    """-> the lines of `merge --audit-prs --labels`, a dry run: one line per pull request in any state, `#n branch head STATE; types: <type labels of its diff>`, where
    STATE is open, draft, merged or closed. A closed pull request that is not merged ends `; state: replaced by #m` when a REPLACED_MARKER pointer comment says so
    (replaced_by), else `; state: no ruling`: no label is chosen for it. The types come from one fetch of the pull heads (fetch_pull_heads) and one
    `git diff base.sha...head.sha` per pull request, never the base branch's name and never pulls/N/files; a diff git cannot read prints `types: unknown (why)`.
    GitHub is read with GETs only. The git fetches write refs and objects in the clone, never its work tree or index. Cost: the pulls list (one call per 100), the repo's comments since REPLACED_SINCE
    when any closed pull request is unmerged, one `git fetch` of the pull heads, one `git fetch` for each base or head commit the clone lacks, one git process per pull request. A list row with no merged_at is read singly (pulls/N). The reads are
    bulk reads: a budget under a tenth is a Stop."""
    root = h.cwd or "."
    with _m.bulk_reads(h):
        pulls, merged = audit_pulls(h)
        pointers = h.issue_comments(REPLACED_SINCE)[2] if not all(merged.values()) else {}
    if not pulls:
        return ["no pull requests."]
    h.fetch_pull_heads("cannot read the pull request heads")
    lines = []
    for d in sorted(pulls, key=lambda d: d["number"]):
        n, base, head = d["number"], d["base"]["sha"], d["head"]["sha"]
        diff = None
        for _ in range(2):  # a second read after the fetch of a commit the clone lacks
            c, out = _m.git(root, "diff", "--name-only", "-z", f"{base}...{head}")
            if not c:
                diff = out
                break
            for x in (base, head):
                h.fetch_commit(x)
        if diff is None:
            types = f"unknown ({' '.join(out.split())[:200]})"
        else:
            types = ", ".join(sorted(pr_types(p for p in diff.split("\0") if p))) or "none"
        state = "open" if d["state"] == "open" and not d.get("draft") else "draft" if d["state"] == "open" else "merged" if merged[n] else "closed"
        note = ""
        if state == "closed":
            by = _m.replaced_by(pointers.get(n))
            note = f"; state: replaced by #{by}" if by else "; state: no ruling"
        lines.append(f"#{n} {d['head']['ref']} {head[:9]} {state}; types: {types}{note}")
    return lines

STATUS_WHY = {_m.STATUS_WRAPPED: "a Merged in pointer", _m.STATUS_SUPERSEDED: "a Replaced by pointer", _m.STATUS_DEAD_END: "a Dead end pointer", _m.STATUS_UNKNOWN: "closed, no pointer"}  # why a closed pull request reads each label; no `;`, so a row's why field holds it

def pr_status(state, merged, pointer, waits, labels):
    """-> (add, remove, why, judge): the one rule of the status labels (decision pr-ledger, `### Status labels`); add and remove are sets of label names, why is a short reason
    with no `;`, and judge is a reason a person must read, or "". Pure; it reads no file and makes no call. `state` is draft, open or closed, and `merged` says a closed one merged;
    `pointer` is the status label the newest pointer comment names (a STATUS_LABELS name) or None; `waits` is the `debt:..` or `page:..` item of the newest Waits on: line, or
    None; `labels` are the names it carries.
    Merged: no status label. Closed and unmerged: the pointer's status, else status:unknown, and a hold label it carries is kept and judged. Open: no status label. A draft with
    no Waits on: line gets no label and no judge: no label comes from an idle time (owner, 08:52 CST Dec 2, 2026). A hold label (held, parked, replaced) is never removed."""
    have = set(labels)
    held = [x for x in _m.PR_HOLD_LABELS if x in have]
    drop, add, judge = {x for x in _m.STATUS_LABELS if x in have}, set(), ""
    if state == "closed":
        want = None if merged else pointer if pointer in _m.STATUS_LABELS else _m.STATUS_UNKNOWN
        why = "merged" if merged else STATUS_WHY[want]
        add, drop = ({want} - have if want else set()), drop - {want}
        judge = ", and ".join(x for x in ("closed with no pointer: dead end or unknown?" if want == _m.STATUS_UNKNOWN else "", f"closed and still carries {', '.join(held)}, kept" if held else "") if x)
    elif state == "draft" and not waits:
        why = "draft, no Waits on: line"
    else:
        why = "draft with a Waits on: line" if state == "draft" else "open, ready"
    return add, drop, why, judge

def status_of(labels, add, remove):
    """-> the label a sweep row names as the pull request's status after the change: the first STATUS_LABELS name it carries, else its first hold label, else `none`."""
    after = (set(labels) - remove) | add
    return next((x for x in (*_m.STATUS_LABELS, *_m.PR_HOLD_LABELS) if x in after), "none")

def audit_status_labels(h, since, write=False):
    """-> (lines, failed) of `merge --audit-prs --labels --status`, the sweep of the status labels (decision pr-ledger, `### Status labels`): one line per pull request inside the
    date floor `since`, `#n STATE; status: <label|none> (why); waits: <item|none>`, plus `; JUDGE: <reason>` where a person must read it (pr_status). STATE is open, draft,
    merged or closed. A pull request is inside the floor when its newest time is: closed_at or merged_at for a closed one, else the later of created_at and updated_at. The floor limits the pointer read: a pointer comment posted before it is not read. A `Waits on:` line is read for every open draft with a row, whatever
    its date, by a second read of the repo's comments since the oldest such draft was created (a line cannot predate its pull request). While STATUS_WRITE_OPEN is False, `write` is a Stop
    with STATUS_WRITE_HELD, before any read or write. Without `write` it is a dry run. With `write` each row's change is applied:
    one POST for the labels it gains and one DELETE for each it loses (apply_label_diff), none when nothing differs, and `; WROTE: +a -b` ends the row. A failed write prints `; UNKNOWN:`
    on the row, counts in `failed`, and the sweep goes on. It never closes a pull request, and it touches no type, batch, held, parked or replaced label. A draft with no
    `Waits on:` line reads `none (draft, no Waits on: line)`: no label, no JUDGE, and no read of a head or its date (no label comes from an idle time).
    Cost: the pulls list (one GET per 100), one read of the repo's comments per page since `since` (the pointers), a second one per page since the oldest open draft with a row was created,
    only when that is before `since` (the Waits on: lines: every comment page of the repo since that date, so the cost grows with the oldest draft's age, not with the draft count; a read past PAGE_CEILING pages is a Stop), a read of pulls/N for each closed pull request whose list row has no merged_at,
    and with `write` one write per changed label call, none when nothing changes; no git process. The GETs are bulk reads:
    a budget under a tenth is a Stop."""
    if write and not STATUS_WRITE_OPEN:
        raise _m.Stop(STATUS_WRITE_HELD)
    floor = _m.gh_epoch(since)
    if floor is None:
        raise _m.Stop(f"{since!r} is not a UTC time like 2026-11-14T00:00:00Z {STATUS_LABEL_CITE}")
    def latest(d):
        keys = ("closed_at", "merged_at") if d["state"] != "open" and any(d.get(k) for k in ("closed_at", "merged_at")) else ("created_at", "updated_at")
        return max((t for t in (_m.gh_epoch(d.get(k)) for k in keys) if t is not None), default=floor)  # a pull request with no readable time cannot be shown to be outside the floor
    with _m.bulk_reads(h):
        pulls, merged = audit_pulls(h)
        inside = sorted((d for d in pulls if latest(d) >= floor), key=lambda d: d["number"])
        notes, waits = {}, {}
        if inside:
            waits = h.issue_comments(since, status=notes)[3]
            drafts = [d for d in inside if d["state"] == "open" and d.get("draft")]
            made = min((t for t in (_m.gh_epoch(d.get("created_at")) for d in drafts) if t is not None), default=None)  # a Waits on: line cannot predate its pull request
            if made is not None and made < floor:
                wide = h.issue_comments(_m.datetime.datetime.fromtimestamp(made, _m.datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))[3]
                waits = {**waits, **{d["number"]: wide[d["number"]] for d in drafts if d["number"] in wide}}
    if not inside:
        return ["no pull requests." if not pulls else f"no pull requests since {since}."], 0
    lines, failed = [], 0
    for d in inside:
        n, labels = d["number"], [x.get("name") for x in d.get("labels") or []]
        state = "closed" if d["state"] != "open" else "draft" if d.get("draft") else "open"
        item = _m.pr_waits_item(waits.get(n))
        add, remove, why, judge = pr_status(state, merged.get(n, False), (notes.get(n) or [None])[-1], item, labels)
        line = (f"#{n} {'merged' if merged.get(n) else state}; status: {status_of(labels, add, remove)} ({why}); waits: {item or 'none'}"
                + (f"; JUDGE: {judge}" if judge else ""))
        if write and (add or remove):
            try:
                apply_label_diff(h, n, sorted(add), sorted(remove))
                line += f"; WROTE: {' '.join([f'+{x}' for x in sorted(add)] + [f'-{x}' for x in sorted(remove)])}"
            except (_m.Stop, OSError, _m.subprocess.TimeoutExpired, ValueError) as e:
                failed += 1
                line += f"; UNKNOWN: the labels were not written: {' '.join(str(e).split())[:300]}"
        lines.append(line)
    return lines, failed

def audit_prs(h, labels=False):
    """-> (lines, counts) of `merge --audit-prs`: one line per open pull request, then the gh calls of each route. Two bulk reads and no per-PR call: the open pull
    list (one call per 100) and the repo's comments since the oldest open pull request (issue_comments). A lane-lint PASS counts as counted_lints reads it: one git fetch per base that holds a PASS with no ready line, and, where that base declares readyChecks and is not "none", head_none_stamp's reads for each pull request with such a PASS (a branch fetch when its head is not local). A line holds the number, branch, head, draft or ready,
    the mergeable state (UNKNOWN: the list does not carry it, and a read for each pull request is the cost this audit avoids), the newest review record's
    last round and verdict, and the lane-lint state at that head. Writes nothing, no file and no temp file. A bulk read under a tenth of the budget is a Stop.
    With `labels` it prints audit_type_labels' lines instead."""
    if labels:
        return audit_type_labels(h), [f"{method} {route}: {count}" for (method, route), count in sorted(h.route_counts.items())]
    with _m.bulk_reads(h):
        pulls = h.pages("pulls", fields={"state": "open"})
        made = [d["created_at"] for d in pulls if d.get("created_at")]
        since = min(made) if made else _m.datetime.datetime.fromtimestamp(h.now(), _m.datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if not pulls else "1970-01-01T00:00:00Z"  # no open pull request: nothing to match, so the read is of the newest comments only
        records, lints, _pointers, _waits = h.issue_comments(since)
    lines, root, configs = [], h.cwd or ".", {}
    for d in sorted(pulls, key=lambda d: d["number"]):
        n, sha = d["number"], d["head"]["sha"]
        try:
            lint = _m.lint_state(_m.counted_lints(lints.get(n, []), root, _m.DEFAULT_CONFIG, d["base"]["ref"], sha, d["head"]["ref"], configs), sha)
            if d.get("draft") and lint == "none" and _m.lint_state(lints.get(n, []), sha) == "pass":  # a draft's lane lint: its ready rows run at the ready step
                lint = "ready rows owed"
        except _m.Stop:  # the base's config is unread, so whether a PASS counts is unknown
            lint = "unknown"
        rows = records.get(n)
        rec = _m.parse_review(rows[-1][0]) if rows else None
        rec = rec if rec and rec["n"] == n else None
        if not rows:
            review = "none"
        elif not rec:
            review = "unreadable" + (f" ({_m.unparsed_note(rows[-1][0])})" if _m.parse_review(rows[-1][0]) is None else "")  # a record for another pull request parses, and is named no further
        else:  # a record may hold a fix verifier and no round line (parse_review), so its fix verifier stands in for the last round
            i, role, _model, verdict = rec["rounds"][-1] if rec["rounds"] else (None, None, None, None)
            fix = rec["fix"]
            review = (f"round {i} {verdict} ({role})" if i else f"fix verifier {fix[3]} ({fix[1]})" if fix else "no round")
            review += "" if rec["head"] == sha else ", at an older head"
        lines.append(f"#{n} {d['head']['ref']} {sha[:9]} {'draft' if d.get('draft') else 'ready'} {(d.get('mergeable_state') or 'unknown').upper()} "
                     f"review: {review}; lint: {lint}")
    return lines or ["no open pull requests."], [f"{method} {route}: {count}" for (method, route), count in sorted(h.route_counts.items())]
