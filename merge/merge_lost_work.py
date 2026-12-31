"""The lost-work family of the merge tool (decision merge-split-by-family): the review tally, the `--reviewed` lines and JSON, the lost-work rows, the ledger, and the footer's session id.

merge/merge.py loads this file at its end, by path, as a new module for each copy of merge.py (`load_family`), so two copies of merge.py hold two copies of this code. It keeps each name here: `name = _lw.name`.
Each name that merge.py binds is read here as `_m.<name>` when the code runs, never bound at the top: `_m` is a view of that copy's own globals, set before this file runs. A patch of merge.<name> then reaches this code, and no copy reads another's names.
A name defined here is called here by its own name, so a test patches it as merge._lw.<name>; merge.py's own callers (reviewed_roots, run_main) read the rebound merge.<name>.
This file never imports merge: under the guard the merge module is named merge_tool, so that import would load a second copy.
"""
_m = globals()["_m"]  # set by merge.py's load_family before this file runs; read as a global so that a static check sees it bound

def footer_session(body):
    """The session id (`session_X`) in the attribution footer of a pull request body, the last one a `claude.ai/code/session_X` URL names, or None."""
    found = _m.LANE_SESSION.findall(body or "")  # glossary-ok: LANE_SESSION is the name of the constant in merge/merge.py, the one home of the footer pattern
    return found[-1] if found else None

def review_tally(h, since, split=None):
    """-> the lines of `merge --review-tally`: the review outcomes in the records posted since `since`, one section per `split` side, or one `all` section.
    One list read (issue_comments), so the cost is that read: no file, no timer. A pull request starts at its first record that holds a reviewer line for the first round
    line. A record that parse_review refuses counts as unknown and is skipped: it starts nothing and drops nothing, so a later valid record still counts.
    A record whose PR line names another pull request is not counted on the thread it is posted on (own_records reads the PR line the same way). Each round
    counts once per pull request, from the first record at or after the start that holds a reviewer line of it, since a later record reprints the earlier
    rounds. A design-reviewer line is no round and starts nothing. The section is by the created time of the starting record, or of the first record when
    none starts; a time the read did not give is unknown. A second round that is PARTIAL or missing reads as none in the follow-up of a first-round FAIL."""
    records = h.issue_comments(since)[0]
    cut = _m.iso_time(split) if split else None
    names = ("before the split", "after the split") if split else ("all",)
    tallies = {name: {"rounds": {}, "follow": [0, 0, 0], "unknown": 0} for name in names}
    for n in sorted(records):
        rows = []  # (the record, or None for a refused one; created time); a record that names another pull request is left out
        for body, created, _updated in records[n]:
            own = _m.own_records(n, [body])
            if own:
                rows.append((own[0], created))
            elif _m.parse_review(body) is None:
                rows.append((None, created))
        if not rows:
            continue
        start = next((i for i, (rec, _c) in enumerate(rows) if rec and any(r[0] == 1 and r[1] == _m.REVIEW_ROLES[0] for r in rec["rounds"])), None)
        when = _m.iso_time(rows[start or 0][1])
        if split and when is None:
            tallies[names[0]]["unknown"] += 1
            continue
        t = tallies[names[1] if split and when >= cut else names[0]]
        t["unknown"] += sum(1 for rec, _c in rows if rec is None)
        if start is None:
            continue
        seen, first = set(), {}
        for rec, _c in (row for row in rows[start:] if row[0]):
            mine = [(i, model.lower(), verdict) for i, role, model, verdict in rec["rounds"] if role == _m.REVIEW_ROLES[0]]
            for i, model, verdict in mine:
                if i not in seen:
                    counts = t["rounds"].setdefault((i, model), {})
                    counts[verdict] = counts.get(verdict, 0) + 1
                    first.setdefault(i, verdict)
            seen |= {i for i, _model, _v in mine}
        if first.get(1) == "FAIL":
            t["follow"][{"PASS": 0, "FAIL": 1}.get(first.get(2), 2)] += 1
    out = []
    for name, t in tallies.items():
        out.append(name)
        out += [f"round {i}, {model}: PASS {c.get('PASS', 0)}, FAIL {c.get('FAIL', 0)}" for (i, model), c in sorted(t["rounds"].items())]
        out.append("round 1 FAIL, then round 2: PASS {}, FAIL {}, none {}".format(*t["follow"]))
        out.append(f"unknown: {t['unknown']}")
    return out

def reviewed_lines(h, cfgrel=None, live=None):
    """-> (lines, ok) of `merge --reviewed` (see reviewed_read, which holds the gh cost of one repo): its lines, then its two number lines, then, with `live`
    (the publisher's live-work file), the lost-work rows (lost_work_rows); ok is False when a row reads unknown. `--root` runs this once per root, so the
    gh calls scale with the number of roots; no new process, file or timer."""
    if live is None:
        lines, _pulls, totals = _m.reviewed_read(h, cfgrel)
        return lines + totals, True
    facts = {}
    lines, pulls, totals = _m.reviewed_read(h, cfgrel, facts)
    rows, ok = lost_work_rows(h, pulls, facts, live)
    return lines + totals + rows, ok

def reviewed_json(h, cfgrel=None):
    """-> the object `merge --reviewed --json` prints: {readAt, rows}. readAt is the time the read began (ISO, UTC, with a zone); rows are the open pull requests'
    {number, act, owner, ageHours, red, blockedOn, lint, lintHead} from reviewed_read, the same rows its text lines print. The roadmap publisher puts the whole object under the
    live file's `ledger` key. Cost: that of reviewed_read, and no more."""
    read_at = _m.datetime.datetime.fromtimestamp(h.now(), _m.datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    rows = []
    _m.reviewed_read(h, cfgrel, ledger=rows)
    return {"readAt": read_at, "rows": rows}

LOST_WORK_OWNER = {"a": "lane", "b": "the lane's own session", "b-archived": "coordinator", "c": "coordinator", "d": "coordinator", "e": "triage", "f": "coordinator"}  # who fixes each state's row
LOST_WORK_UNKNOWN_OWNER = "coordinator"  # an unread lane has no state to route by; the coordinator wakes the silent lane
LOST_WORK_DONE_HOURS = 6  # a done or open or bad review log older than this lists state a or b (the roadmap build's STALE_HANDIN_HOURS); also state f's floor on a branch's newest commit, so a branch pushed minutes ago is not lost work
LOST_WORK_IDLE_HOURS = 12  # a lane idle longer than this with no review log: state c

def lost_work_branches(h, open_refs):
    """-> (branches, why): each branch of origin that state f lists, as {name, sha, ahead, age_h}, by name; `why` is None, or the reason the list was not read
    (then no branch). f: ahead of the base, and none of these: the base, an `archive/` branch, a batch integration branch (BATCH_PREFIX), a lease branch (the prefix of hooks/lease.py REF_PREFIX), a branch with an
    `archive/<name>` copy (its work was filed away), a branch named by an open pull request's head ref (`open_refs`), a branch whose tip a pull request
    of any state (open, closed or merged) holds, read from its refs/pull/N/head, the repo's record branch (layout.record_branch; an unreadable key is no
    list, with a `why`), a branch whose newest commit is under LOST_WORK_DONE_HOURS old. One fetch
    (Host.fetch_lost_work_refs), three for-each-refs (the branches the base does not hold, the archive copies, the pull request heads), one rev-list walk
    of every pull request head past the base, then one rev-list count per branch left; no gh call. One walk, because a `git branch --contains` per
    branch timed out on thousands of branches."""
    import layout  # lint/layout.py: the one home of the record branch's name
    import lease  # hooks/lease.py, on sys.path from the top of merge/merge.py: the one home of the lease branch prefix
    lease_branch_prefix = lease.REF_PREFIX[len("refs/heads/"):]  # a lease branch holds a record with no merge base, so it is never lost work
    root = h.cwd or "."
    try:
        record = layout.record_branch(root)
    except layout.LayoutError as e:  # BranchNameError names the key; an unreadable extras file names itself
        return [], f"{' '.join(str(e).split())[:300]} {_m.READ_CITE}"
    fetched = h.fetch_lost_work_refs()
    if fetched[0]:
        return [], f"git fetch of the branches failed: {' '.join(fetched[1].split())[:300]} {_m.READ_CITE}"
    try:
        h.fetch_pull_heads("cannot tell which branches an open pull request holds")
    except _m.Stop as e:
        return [], ' '.join(str(e).split())[:400]
    code, out = _m.git(root, "for-each-ref", f"--no-merged={_m.LOST_WORK_REFS}{h.base}", "--format=%(refname)\t%(objectname)\t%(committerdate:unix)", _m.LOST_WORK_REFS)
    code2, archived = _m.git(root, "for-each-ref", "--format=%(refname)", f"{_m.LOST_WORK_REFS}archive/")
    if code or code2:
        return [], f"git could not list the branches ahead of {h.base}: {' '.join((out if code else archived).split())[:300]} {_m.READ_CITE}"
    copies = {ref[len(f"{_m.LOST_WORK_REFS}archive/"):] for ref in archived.splitlines()}
    code, listed = _m.git(root, "for-each-ref", "--format=%(refname)", "refs/remotes/origin/pull/")
    if code:
        return [], f"git could not list the pull request heads: {' '.join(listed.split())[:300]} {_m.READ_CITE}"
    pull_heads = [r for r in listed.splitlines() if r.rpartition("/")[2].isdigit()]
    held = set()  # every commit past the base that a pull request of any state holds: a branch tip in it was already put up for review. One walk, not one read per branch
    if pull_heads:
        code, walked = _m.git(root, "rev-list", "--stdin", input="\n".join(pull_heads + [f"^{_m.LOST_WORK_REFS}{h.base}"]) + "\n")
        if code:
            return [], f"git could not read the commits the pull requests hold: {' '.join(walked.split())[:300]} {_m.READ_CITE}"
        held = set(walked.split())
    found = []
    for line in out.splitlines():
        ref, sha, when = line.split("\t")
        name = ref[len(_m.LOST_WORK_REFS):]
        age = max(0.0, (h.now() - int(when)) / 3600)
        if (name == h.base or name == record or name.startswith(("archive/", _m.BATCH_PREFIX, lease_branch_prefix)) or name in open_refs or name in copies or sha in held
                or age < LOST_WORK_DONE_HOURS):
            continue  # every skip comes before the count, so a skipped branch costs no git process
        code, count = _m.git(root, "rev-list", "--count", f"{_m.LOST_WORK_REFS}{h.base}..{sha}")
        if code or not count.isdigit():
            return [], f"git could not count the commits of {name} ahead of {h.base}: {' '.join(count.split())[:300]} {_m.READ_CITE}"
        found.append({"name": name, "sha": sha, "ahead": int(count), "age_h": age})
    return sorted(found, key=lambda b: b["name"]), None

def lost_work_rows(h, pulls, facts, live, found=None):
    """-> (lines, ok): one `lost-work #N (STATE): WHY; owner OWNER` row for each open lane pull request in each of five states, and ok False when any row
    reads unknown. a: a done review log older than 6 h, and neither another open pull request on its base nor the base holds its head (Host.holds_head).
    b: an open or bad review log older than 6 h at h.now(), so one under normal review lists no row; the owner is the session the footer names, or the
    coordinator when there is no footer or that lane is archived. A stale log (its head moved) is no b row: it reads under state c.
    c: no review log, the lane completed or review ready, and its newest thread (`pr` = N) over 12 h before h.now(); a live lane row whose status_bucket
    is no SESSION_BUCKETS name reads unknown, as the roadmap build's idle-lanes list does. d: the lane in the body's footer is archived.
    e: the head ref names a step (lane_head_refs) that reads doing, since an open pull has a `Step:` line for it, and whose lane is absent from the live file or archived. A pull request in two states gets a row for each. A batch
    integration pull request is no lane's and gets none. A lane read that cannot run (a stale live file, no record branch, no thread that names the pull
    request) is `lost-work #N unknown: WHY; owner coordinator` for each pull request it would judge, never no row. Without `live` nothing is read and no row prints.
    f: a branch on origin that lost_work_branches lists; its row is `lost-work branch NAME (f): WHY; owner coordinator`, and a branch list that cannot
    be read is `lost-work branches unknown: WHY; owner coordinator`, with ok False.
    `facts` is reviewed_read's {number: (state, review log time)}. `found`, when a list is given, gains one {pr, key, step, sha, ahead, age_h} dict for each row
    but an unknown branch list (pr is the number, or the branch name for state f; step is the step whose head ref the ref names, else ""; ahead and age_h
    only for f): the one reader the ledger (reviewed_ledger) reads, so it has no second copy of these rules. Cost: the live file and the record branch,
    read once, holds_head's git reads for a state-a candidate only, and one fetch of the branches with one git read per branch ahead of the base; no gh call."""
    if live is None:
        return [], True
    repo = _m.pathlib.Path(h.cwd or ".").resolve()
    now = h.now()
    build = steps = work = None
    try:
        build = _m.load_roadmap_build()
        source, steps, why = build.record_steps(repo)
        if not why:
            work = build.live_work(live, steps, h.repo or build.github_slug(repo, build.extras(repo, source)[0]))
            why = build.live_why(work)
    except (Exception, SystemExit) as e:
        why = f"the lane read stopped: {type(e).__name__}: {' '.join(str(e).split())[:200]}"
    sessions = {r["id"]: r for r in work.get("laneSessions") or []} if not why else {}  # glossary-ok: laneSessions is the key the roadmap build's live_work emits
    step_ids = steps if not why and steps else {}  # the step each head ref names, for a ledger row
    # doing is read from the `Step:` lines of the open pulls, never from the step files (build.read_doing)
    read_steps = build.read_doing(step_ids, {sid for d in pulls for sid in build.line_steps(d.get("body"))}) if step_ids else {}

    def step_of(ref):
        return next((sid for sid in step_ids if ref in build.lane_head_refs(sid)), "")

    heads_by_base = {}
    for d in pulls:
        heads_by_base.setdefault(d["base"]["ref"], {})[d["number"]] = d["head"]["sha"]

    def hours_since(iso):
        try:
            return (now - _m.datetime.datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp()) / 3600
        except (AttributeError, ValueError):
            return None

    out, unknown = [], False
    for d in sorted(pulls, key=lambda d: d["number"]):
        n, ref, session = d["number"], d["head"]["ref"], footer_session(d.get("body"))
        if _m.is_integration_pr({"branch": ref, "body": d.get("body")}):
            continue
        state, created = facts.get(n, (None, None))
        rows = []

        def row(key, text, owner=None):
            rows.append((key, f"lost-work #{n} ({key}): {text}; owner {owner or LOST_WORK_OWNER[key]}"))

        def unread(text):
            text = text if _m.READ_CITE in text else f"{text} {_m.READ_CITE}"
            rows.append(("unknown", f"lost-work #{n} unknown: {text}; owner {LOST_WORK_UNKNOWN_OWNER}"))

        lane = sessions.get(session)
        archived = lane is not None and lane["session_status"] == build.ARCHIVED_SESSION
        age = hours_since(created) if state in ("done", "open", "bad") else None
        if state in ("done", "open", "bad") and age is None:
            unread(f"the {state} review log's time was not read, so its age is unknown")
        elif state == "done" and age > LOST_WORK_DONE_HOURS:
            try:
                others = [sha for m, sha in heads_by_base[d["base"]["ref"]].items() if m != n]
                head = d["head"]["sha"]
                if not any(h.holds_head(head, sha) for sha in others) and not h.holds_head(head, d["base"]["ref"]):
                    row("a", f"done review log {age:.0f} h old, and no other open pull request or the base holds its head")
            except _m.Stop as e:
                unread(' '.join(str(e).split())[:300])
        elif state in ("open", "bad") and age > LOST_WORK_DONE_HOURS:
            lane_text = "its lane is unknown: the pull request body has no session footer" if session is None else f"its lane is {session}"
            row("b", f"the {state} review log is {age:.0f} h old and {lane_text}", owner=LOST_WORK_OWNER["b-archived"] if archived or session is None else session)
        if why:
            unread(why)
        else:
            if archived:
                row("d", f"its lane ({session}) is archived, pull request open")
            if state in (None, "stale") and lane is not None and not archived and lane.get("status_bucket") not in build.SESSION_BUCKETS:
                unread(f"its lane ({session}) row carries no status_bucket enum name, so whether the lane is idle is unread")
            elif state in (None, "stale") and lane is not None and not archived and lane.get("status_bucket") in build.IDLE_BUCKETS:
                if work["threads"] is None:
                    unread(work["threadsWhy"])
                else:
                    times = [t["lastActivity"] for t in work["threads"] if t.get("pr") == n and isinstance(t.get("lastActivity"), str)]
                    ages = [a for a in map(hours_since, times) if a is not None]
                    if not ages:
                        unread(f"no thread names #{n}, so how long its lane ({session}) has been idle is unread")
                    elif min(ages) > LOST_WORK_IDLE_HOURS:
                        row("c", f"no review log at the live head and its lane ({session}) idle {min(ages):.0f} h")
            for sid, step in read_steps.items():
                if ref in build.lane_head_refs(sid) and str(step.get("status")).strip().casefold() in build.LIVE_STATUS:
                    owner = step.get("lane").strip() if isinstance(step.get("lane"), str) else ""
                    held = sessions.get(owner)
                    if held is None or held["session_status"] == build.ARCHIVED_SESSION:
                        row("e", f"head ref {ref} names step {sid}, doing, and its lane {owner or '(none)'} is gone")
            if session is not None and lane is None and not any(key == "e" for key, _text in rows):  # silence would read as a healthy lane
                unread(f"the footer names {session}, which the live file's lanes do not list, so what its lane is doing is unread")
            elif session is None and state in (None, "stale"):  # no footer and no log (or a stale one): nothing names a lane to read, and silence would read as a healthy one
                unread("the pull request body has no session footer and no review log, so its lane is unread")
        out += [text for _key, text in sorted(rows)]
        unknown = unknown or any(key == "unknown" for key, _text in rows)
        if found is not None:
            found += [{"pr": n, "key": key, "step": step_of(ref), "sha": d["head"]["sha"]} for key, _text in rows]
    branches, branch_why = lost_work_branches(h, {d["head"]["ref"] for d in pulls})
    if branch_why:
        out.append(f"lost-work branches unknown: {branch_why}; owner {LOST_WORK_UNKNOWN_OWNER}")
        unknown = True
    for b in branches:
        out.append(f"lost-work branch {b['name']} (f): {b['ahead']} commit{'' if b['ahead'] == 1 else 's'} ahead of {h.base}, newest {b['age_h']:.0f} h old, "
                   f"no open pull request; owner {LOST_WORK_OWNER['f']}")
        if found is not None:
            found.append({"pr": b["name"], "key": "f", "step": step_of(b["name"]), "sha": b["sha"], "ahead": b["ahead"], "age_h": b["age_h"]})
    return out, not unknown

# copy-of: merge/test_lost_work.py: the test pins the file's header on its own, and its LostWorkLedger verdict cases fail when the two differ
VERDICT_COLUMNS = ("PR", "verdict", "kind", "step", "head", "reason")  # the header row of the verdicts file
LEDGER_VERDICTS = ("keep", "rebuild", "close")  # a verdict word that sorts a row
LEDGER_UNKNOWN = "unsorted: unknown-read"
LEDGER_FIELDS = ("pr", "step", "state", "group", "review_log", "age_h", "commits_not_on_main", "subsumed_by", "files", "verdict", "sorted")  # the keys of a ledger row

def read_verdicts(path):
    """-> ({PR text: (verdict, head, step)}, None), or ({}, why) when the verdicts file cannot be read or its header row is not VERDICT_COLUMNS, tab-separated.
    A later row for the same PR replaces an earlier one. A row with fewer than five cells names no head and is left out."""
    try:
        lines = _m.pathlib.Path(path).read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError) as e:
        return {}, f"the verdicts file was not read: {type(e).__name__}: {' '.join(str(e).split())[:200]} {_m.READ_CITE}"
    if not lines or tuple(lines[0].rstrip("\r").split("\t")) != VERDICT_COLUMNS:
        return {}, f"the verdicts file's first line is not the header {' '.join(VERDICT_COLUMNS)}, tab-separated {_m.READ_CITE}"
    found = {}
    for line in lines[1:]:
        cells = line.rstrip("\r").split("\t")
        if len(cells) >= 5:
            found[cells[0].strip()] = (cells[1].strip(), cells[4].strip(), cells[3].strip())
    return found, None

def read_subsumed(path):
    """-> ({PR text: [subsumed_by, ...]}, None), or ({}, why) when `path` cannot be read. Each line is `PR step group record age_h n=<count> subsumed_by=<list>`,
    space-separated, no header; the list is comma-separated, and empty, `-` or `none` is no one. Only subsumed_by is read: the other cells the ledger
    derives from its own reads. A line that names no `subsumed_by=` is left out."""
    try:
        lines = _m.pathlib.Path(path).read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError) as e:
        return {}, f"the subsumed file was not read: {type(e).__name__}: {' '.join(str(e).split())[:200]} {_m.READ_CITE}"
    found = {}
    for line in lines:
        cells = line.split()
        tail = [c for c in cells[1:] if c.startswith("subsumed_by=")]
        if cells and tail:
            names = [x.strip().lstrip("#") for x in tail[0][len("subsumed_by="):].split(",")]
            found[cells[0].lstrip("#")] = [int(x) if x.isdigit() else x for x in names if x and x not in ("-", "none")]
    return found, None

LOST_WORK_UNKNOWN_LINE = _m.re.compile(r"lost-work (#\d+|branches) unknown: ")  # lost_work_rows' unknown lines, which the ledger sends to stderr

def reviewed_ledger(h, live, verdicts, subsumed=None, notes=None, cfgrel=None):
    """-> (rows, count_line, ok): the ledger of `merge --reviewed --live FILE --ledger`. One row for each pull request that lost_work_rows names (the one reader of
    the five states and f; the live file is read once), and one for each state-f branch (pr is the branch name), ordered by pr, pull requests first. A
    pull request in two states is one row, its states joined by a comma. The keys are LEDGER_FIELDS. step is the step whose head ref the ref names,
    else the verdicts file's step; group is that step (the plan's step group). review_log is the newest review log's state, or `none`. age_h is the hours
    since the head commit, and commits_not_on_main its commits the base lacks, both from local git; files are the paths it changes against its merge base
    (`git diff --name-only BASE...HEAD`), or every path of its tip when `git merge-base` exits 1 (no merge base). subsumed_by is read_subsumed's list for the pull request, empty with no `subsumed` file. A pull request row is
    sorted when `verdicts` (read_verdicts) gives it a verdict in LEDGER_VERDICTS at the first 12 characters of its live head, and its verdict then names
    that word; a branch row has no verdict row to match, so it is unsorted. count_line is `unsorted: N` over every row, or LEDGER_UNKNOWN when any read
    stopped: the verdicts file, the subsumed file, the lost-work rows (an unknown row, such as a failed branch fetch), the fetch of the pull request
    heads, or a git read of a row. A count over rows a read left out would read as clear. ok is False when a read stopped. `notes`, when a list is given,
    gains the why line of each stopped read. Cost: reviewed_read's gh calls and lost_work_rows' reads, then git only: one fetch of the pull request
    heads, and three git reads per row (a fourth and fifth only on a failed diff); no gh call, no new file."""
    facts, found, whys = {}, [], []
    _lines, pulls, _totals = _m.reviewed_read(h, cfgrel, facts)
    rows, read_ok = lost_work_rows(h, pulls, facts, live, found)
    whys += [line for line in rows if LOST_WORK_UNKNOWN_LINE.match(line)]
    marks, verdicts_why = read_verdicts(verdicts)
    given, subsumed_why = read_subsumed(subsumed) if subsumed else ({}, None)
    whys += [why for why in (verdicts_why, subsumed_why) if why]
    read_ok = read_ok and not verdicts_why and not subsumed_why
    root, base = h.cwd or ".", f"{_m.LOST_WORK_REFS}{h.base}"
    try:
        h.fetch_pull_heads("cannot read the pull request heads")
    except _m.Stop as e:
        whys.append(' '.join(str(e).split())[:400])
        read_ok = False
    by_pr = {}
    for f in found:
        by_pr.setdefault(f["pr"], []).append(f)
    out = []
    for pr in sorted(by_pr, key=lambda x: (isinstance(x, str), x)):
        entries = by_pr[pr]
        sha = entries[0]["sha"]
        mark = marks.get(str(pr))
        step = next((e["step"] for e in entries if e["step"]), "") or (mark[2] if mark else "")
        if isinstance(pr, int):
            review_log = facts.get(pr, (None, None))[0] or "none"
            code, count = _m.git(root, "rev-list", "--count", f"{base}..{sha}")
            ahead = int(count) if not code and count.isdigit() else None
            code, when = _m.git(root, "log", "-1", "--format=%ct", sha)
            age = round(max(0.0, (h.now() - int(when)) / 3600), 1) if not code and when.isdigit() else None
        else:
            review_log, ahead, age = "none", entries[0]["ahead"], round(entries[0]["age_h"], 1)
        # A branch with no merge base (exit 1) has no `base...sha` diff: every path of its tip is what it changes. Any other failed read stays a stop.
        # A shallow clone cuts history, so there exit 1 may be the cut, not a missing base: only a full clone (is_shallow False) may list the tip.
        code, names = _m.git(root, "diff", "--name-only", f"{base}...{sha}")
        cut = False
        if code and _m.git(root, "merge-base", base, sha)[0] == 1:
            import git_reads  # hooks/git_reads.py, on sys.path from the top of merge/merge.py
            if git_reads.is_shallow(root, hang=_m._nowindow.hang_seconds_default()) is False:
                code, names = _m.git(root, "ls-tree", "-r", "--name-only", sha)
            else:
                cut = True
                whys.append(f"lost-work ledger row {pr}: git found no merge base with {h.base}, and this clone is shallow or could not say, so the cut may hide it {_m.READ_CITE}")
                read_ok = False
        if not cut and (code or ahead is None or age is None):
            whys.append(f"lost-work ledger row {pr}: git could not read its commits ahead of {h.base}, its age or its files {_m.READ_CITE}")
            read_ok = False
        word = mark[0] if mark and isinstance(pr, int) and mark[0] in LEDGER_VERDICTS and mark[1] == sha[:12] and not verdicts_why else ""
        out.append(dict(zip(LEDGER_FIELDS, (pr, step, ",".join(sorted(e["key"] for e in entries)), step, review_log, age, ahead, given.get(str(pr), []),
                                            names.splitlines() if not code else [], word, bool(word)))))
    if notes is not None:
        notes += whys
    count_line = f"unsorted: {sum(1 for row in out if not row['sorted'])}" if read_ok else LEDGER_UNKNOWN
    return out, count_line, read_ok

def reviewed_block(h, cfgrel=None, live=None):
    """-> (lines, ok) of one `--root` block: `repo OWNER/NAME:`, then that repo's reviewed lines and its two number lines. Each lane merges on its own, so no line names a
    batch to open or build. A Stop in reviewed_read raises; reviewed_roots prints it as the root's unknown line. With `live`, the lost-work rows
    (lost_work_rows) follow the reviewed lines, and an unknown row makes ok False.
    Cost: that of reviewed_lines, and no more."""
    lines, ok = reviewed_lines(h, cfgrel, live)
    return [f"repo {h.repo}:", *lines], ok
