"""The PR ledger family of the merge tool (decision merge-split-by-family): the next act of each open pull request (`merge --reviewed`) and the release check (`merge --release-check`).

merge/merge.py loads this file at its end, by path, as a new module for each copy of merge.py (`load_family`), so two copies of merge.py hold two copies of this code. It keeps each name here: `name = _pl.name`.
Each name that merge.py binds is read here as `_m.<name>` and never imported. `_m` is a view of that copy's own globals, set before this file runs. A patch of merge.<name> then reaches this code, and no copy reads another's names.
A name defined here is called here by its own name, so a test patches it as merge._pl.<name>; merge.py's own callers read the rebound merge.<name>.
This file never imports merge: under the guard the merge module is named merge_tool, so that import would load a second copy.
"""
_m = globals()["_m"]  # set by merge.py's load_family before this file runs; read as a global so that a static check sees it bound

# The PR ledger (decision pr-ledger, part 1): each open pull request gets one next act, read from GitHub alone.
PR_STATE_AGE_HOURS = {"batch": 24}  # hours a next act may wait before it reads RED, by act. Only `batch` has a limit, an unmeasured first guess at one batch cycle (decision pr-ledger). An act with no key has no limit: batch run, the lane acts, waits on, blocked on
PR_HOLD_LABELS = ("held", "parked", "replaced")  # a label that holds a pull request when a `Waits on:` line names what it waits for
PR_BATCH_LABEL = "batch"  # an integration pull request in a batch run
PR_RECORD_STATES = ("done", "open", "stale")  # the review states that give a record act; bad gives none, so it falls to the label, blocked and draft rules
PR_WAITS_LINE = _m.re.compile(r"Waits on: ((?:debt|page):[A-Za-z0-9][A-Za-z0-9._-]*)(?: \([^()]*\))?")  # an optional trailing `(note)` is not part of the item

def gh_epoch(ts):
    """-> the epoch seconds of a GitHub timestamp, or None when `ts` is missing or unreadable."""
    try:
        return _m.datetime.datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()
    except (AttributeError, ValueError):
        return None

def pr_waits_item(notes):
    """-> `debt:<slug>` or `page:<item id>` from the newest comment of `notes` (issue_comments' waits part, oldest first) with a whole `Waits on:` line that names one; else None."""
    for body, _created in reversed(notes or []):
        for line in reversed(body.splitlines()):
            m = PR_WAITS_LINE.fullmatch(line.strip())
            if m:
                return m.group(1)
    return None

def pr_next_round(rec, earlier=()):
    """-> the round an open record owes next (review_next_round: also after a failed fix verifier), or None when no round is left or the fix verifier failed after a pass past the first round, which pr_next_act reads as a new pull request.
    `earlier` is the pull request's earlier parsed records: a record with only a Fix check line stands on their rounds."""
    return _m.review_next_round(rec, earlier, _m.review_policy()[1])

def pr_event_label(row):
    """-> the label whose events date the act of `row`, or None when its act reads no label events: only a pull request that reaches the hold rule, with a
    hold label and a valid `Waits on:` line, or with the batch label. The one home of that test: reviewed_read reads events for it, pr_next_act takes its act from it."""
    if row["state"] in PR_RECORD_STATES:
        return None
    held = [x for x in PR_HOLD_LABELS if x in row["labels"]]
    if held and row["waits"]:
        return held[0]
    return PR_BATCH_LABEL if PR_BATCH_LABEL in row["labels"] else None

def pr_next_act(row, now):
    """-> (act, owner, age_hours, red): the one next act of an open pull request, and whether it has waited past its limit (PR_STATE_AGE_HOURS). Pure; `now` is epoch seconds.
    `row` holds: state (the newest record's review state at the live head, or None for no record), record_at (epoch the record was posted), next_round
    (of an open record; None when it owes no further round, which reads act `new pull request`), fix (the record's Fix check tuple, or None), after_pass (optional: its Fix check FAILed after review had passed short of
    the last round, failed_after_pass, so a stale record too reads act `new pull request`), lint (a lane-lint PASS names the live head), labels, waits (`debt:..`/`page:..` or
    None), label_at (epoch of the last `labeled` event of pr_event_label, or None), based_on (the open pull request this one stacks on: its head branch is
    this one's base ref, or None), draft, touched (epoch of the last update), carried_by (optional: the open integration PR whose freeze block carries this lane).
    The first match wins, in decision pr-ledger's order: a done record (act batch, owner lane; `in #N` when an open integration PR #N carries the lane, so no
    front PR route merges it alone; with no lane-lint PASS at the live head, act lane
    lint, owner lane: the join refuses it until the lane runs `merge --lane-lint`; on a draft, act `merge --ready`, owner lane, with or without a lint
    PASS or an unreadable lint, the coordinator's reading of the owner's 13:06 CST Nov 20 ruling (after its last review a PR goes ready by `merge --ready` and merges on the first
    proof of its head); a lint FAIL keeps the draft on act lane lint), an open record, a stale record, the hold label, the batch label, a
    stacked pull request, a hold label with no valid `Waits on:` line (act none, red, even on a draft: no hold rule holds it), a draft with no record,
    none. Blocked on #N is never red here: it is red while #N is red, which the caller resolves."""
    state, hours = row["state"], lambda since: max(0.0, (now - since) / 3600)
    if state in PR_RECORD_STATES:
        since = row["record_at"] or row["touched"]
        if state == "done" and row["draft"] and row["lint"]:  # a reviewed draft: the lane's one act is `merge --ready`. Only a lint FAIL clears row["lint"] for a draft (the lane lint act below); an unknown lint leaves it set, so the draft reads `merge --ready`
            act, owner = "merge --ready", "lane"
        elif state == "done":
            act, owner = ("lane lint", "lane") if not row["lint"] else (f"in #{row['carried_by']}", "lane") if row.get("carried_by") else ("batch", "lane")
        elif state == "open":
            act, owner = (f"lane round {row['next_round']}" if row["next_round"] else "new pull request"), "lane"
        else:
            act, owner = ("new pull request" if row.get("after_pass") else "fix verifier" if row["fix"] is None else "fresh full review"), "lane"
    else:
        label = pr_event_label(row)
        since = row["label_at"] or row["touched"]
        if label == PR_BATCH_LABEL:
            act, owner = "batch run", "lane"
        elif label:
            act, owner = f"waits on {row['waits']}", ("owner" if row["waits"].startswith("page:") else "coordinator")
        elif row["based_on"]:
            act, owner, since = f"blocked on #{row['based_on']}", "lane", row["touched"]
        elif any(x in row["labels"] for x in PR_HOLD_LABELS):  # label without a valid Waits line, else pr_event_label had named it
            return "none", "triage", hours(row["touched"]), True
        elif row["draft"]:
            act, owner, since = "lane round 1", "lane", row["touched"]
        else:
            return "none", "triage", hours(row["touched"]), True
    age, limit = hours(since), PR_STATE_AGE_HOURS.get(act)
    return act, owner, age, limit is not None and age > limit

def reviewed_read(h, cfgrel=None, facts=None, ledger=None):
    """-> (lines, pulls, totals): the lines of `merge --reviewed`, built before any is printed so a failed read prints none; the open pull request rows; and
    the two PR ledger number lines (decision pr-ledger). Each open pull request gets a line, `#<n> <branch> <sha9> <state>: <why>; next: <act>, owner <owner>,
    age <H>h[, RED]; CI <ci>`; one with no record of its own and no carried one too reads state `no record`, CI not read, and the `no record:` line names it as
    well. A pull request is stacked, and reads `blocked on #N`, when its base ref names the head branch of open pull request #N; a `Based on #N` body line
    stacks nothing. A done record on a ready pull request with no lane-lint PASS at the live head (and no `lint skipped`) reads act `lane lint`, owner lane; else act `batch`. A done record on a draft reads state `ready`, act `merge --ready`, owner lane, with or without a lane-lint PASS, and with an unreadable lint too, which is no finding; only a lint FAIL keeps it on act `lane lint` (the coordinator's reading of the owner's 13:06 CST Nov 20 ruling). The
    longest wait from a done record counts all three acts. On top of the reads below: one `issues/<n>/events` list for each pull request that pr_event_label names
    (a batch label, or a hold label with a valid `Waits on:` line). Two list reads (the open pull requests, then the
    repo's comments since the oldest one) and, for each ready pull request that has a record, three `gh` calls: the check runs, the commit statuses and the workflow run list (`head_state`'s `actions/runs` read) of its head,
    read once (the lint step's rollup read and the CI state share them through the memo; Host.runs keeps the run list there, so a head whose check rows link two runs reads it once too), and the ruleset and the branch protection once a run (decision pr-review-record, the cost;
    decision gh-api-budget). The two list reads are bulk reads: each stops when the budget is under a tenth. The comment list pages every comment of the repo since the oldest open pull request.
    The same list holds the lane-lint comments: a done record counts as done only with a lane-lint PASS at the live head (lint_state), else its line
    names `merge --lane-lint <n>`; no extra call. A ready pull request with no such PASS adds one rollup_green read (the check runs and the commit
    statuses, the same two calls head_state reuses): a green all-jobs-passed on the live head reads `lint skipped`, as the join (lint_check) does, and the state stays done. Each record's clean-merge walk judges against the host's base at entry, the repo's default branch, never the pull
    request's own base. A claim commit on the reviewed head carries the record (claim_only, with the stamp config `cfgrel`). The lint carries to the
    live head by a claim chain, clean merges of main with or without a claim chain after them, or an equal tree with the source a replacement names (lint_carried, the one home), as the join reads it; a lint that does not
    carry, an unreadable merge-tree too, reads `no lint` unless the rollup is green. That reads git in the host's checkout, and fetches a pull request head it lacks.
    `facts`, when a dict is given, gains {number: (the log's own state, never a lint state, created_at of its own newest review log)} for each open pull request, (None, None) for one with
    no log of its own (a carried log is no log of its own here): what lost_work_rows reads, from the same two list reads, so it adds no gh call.
    `ledger`, when a list is given, gains one row {number, act, owner, ageHours, red, blockedOn, lint, lintHead} for each open pull request, in number order (`lint` is the lint state, none, fail or unknown, of a done record held for its lint, else null; on a reviewed draft it is the lint state of the live head, pass too, and `lintHead` is the head that PASS names, else null; ready_batch_numbers reads both): the rows the text
    lines print, built after the blocked-on red fix-up, so `merge --reviewed --json` (reviewed_json) and the lines read one source; it adds no gh call."""
    main, cfgrel, root, now = h.base, cfgrel or _m.DEFAULT_CONFIG, h.cwd or ".", h.now()
    with _m.bulk_reads(h):
        pulls = h.pages("pulls", fields={"state": "open"})
        if not pulls:
            return ["no open pull requests."], [], ["longest wait from a done record: 0.0h", "open PRs with no next act: 0"]
        rows, lints, _pointers, waits = h.issue_comments(_m.comment_floor(h, pulls, now))
    records = {n: [r[0] for r in rs] for n, rs in rows.items()}  # reviewed_read needs the bodies only
    posted = {n: gh_epoch(rs[-1][1]) for n, rs in rows.items()}  # when each newest record was posted
    heads = {}  # head branch -> the open pull requests that hold it, so a pull request whose base ref is one of them is stacked on it
    carried = _m.integration_carriers(pulls)  # lane number -> the lowest open integration PR that carries it (read from the bodies in hand: no call)
    for d in sorted(pulls, key=lambda d: d["number"]):
        heads.setdefault(d["head"]["ref"], []).append(d["number"])
    lines, bare, acts, longest, lint_words, lint_heads_named = [], [], {}, 0.0, {}, {}
    configs = {}  # one config read per base for counted_lints
    for d in sorted(pulls, key=lambda d: d["number"]):
        n, sha, bodies = d["number"], d["head"]["sha"], records.get(d["number"])
        if facts is not None:
            facts[n] = (None, None)
        based = min((x for x in heads.get(d["base"]["ref"], []) if x != n), default=None)  # a base ref that is no open pull request's head blocks nothing
        row = {"state": None, "record_at": posted.get(n), "next_round": None, "fix": None, "lint": True, "draft": bool(d.get("draft")),
               "labels": [x.get("name") for x in d.get("labels") or []], "waits": pr_waits_item(waits.get(n)), "label_at": None,
               "based_on": based, "touched": gh_epoch(d.get("updated_at")) or gh_epoch(d["created_at"]) or now, "carried_by": carried.get(n)}
        rec, source = None, None  # the record the act reads: the pull request's own newest one, else the one it carries from its source
        if not bodies:
            source = _m.replaces_source(n, d.get("body"))
            state, why = _m.live_review_state(h, None, sha, main, cfgrel, source=source) if source else ("none", "")
        else:
            rec = _m.parse_review(bodies[-1])
            rec = rec if rec and rec["n"] == n else None
            state, why = _m.live_review_state(h, rec, sha, main, cfgrel, _m.own_records(n, bodies[:-1]))
            if _m.parse_review(bodies[-1]) is None:  # unreadable, as against a record that names another pull request: name the comment and the cause
                why += f" ({_m.unparsed_note(bodies[-1])})"
        if state == "none":
            bare.append(f"#{n}")
            state, why, ci = "no record", "no review record comment", "draft, no run" if d.get("draft") else "not read"
        else:
            if source and state in PR_RECORD_STATES:  # an unread source reads unknown above and holds no record rule, so only a read carry is read again
                source_log = h.source_comments(source)[0].get(source) or []  # cached by live_review_state's carry read
                rec = _m.parse_review(source_log[-1][0]) if source_log else None
            row["state"], row["fix"] = state, rec and rec.get("fix")
            if state == "stale" and row["fix"] and row["fix"][3] == "FAIL":
                held = [*(_m.own_records(n, bodies[:-1]) if bodies else _m.own_records(source, [r[0] for r in source_log[:-1]])), rec]
                row["after_pass"] = _m.failed_after_pass(held, _m.review_policy()[1])
            if state == "open":
                row["next_round"] = pr_next_round(rec, _m.own_records(n, bodies[:-1]) if bodies else ()) if rec else 1
            log_state = state  # the log's own state, kept before a missing lane-lint turns the line's state into a lint state; lost_work_rows judges the log
            if state == "done":
                def counted(found, base=d["base"]["ref"], sha=sha, branch=d["head"]["ref"]):
                    return _m.counted_lints(found, root, cfgrel, base, sha, branch, configs)
                lint_head = sha

                def read(keep, base=d["base"]["ref"], sha=sha, body=d.get("body")):
                    """-> (the lint state at `sha`, the head its PASS names) of the comments that `keep` keeps."""
                    own = keep(lints.get(n, []))
                    lint = _m.lint_state(own, sha)
                    if lint == "none":
                        carrying = _m.lint_carrying_head(root, cfgrel, base, n, _m.lint_passed(own), sha, h, _m.source_lint_passed(h, n, body, keep)[1])
                        if carrying:
                            return "pass", carrying
                    return lint, sha
                try:
                    lint, lint_head = read(counted)
                    if d.get("draft") and lint != "pass":  # a draft's PASS without the ready line is its lane lint: the ready step runs the ready rows
                        unsaid, named = read(lambda found: found)
                        if unsaid == "pass":
                            lint, lint_head, why = "pass", named, f"{why}; ready rows owed"
                except _m.Stop:  # the base's config is unread, so whether the PASS counts is unknown, never a pass
                    lint = "unknown"
                if d.get("draft"):
                    lint_words[n] = lint  # a reviewed draft's row carries its lint state, so ready_batch_numbers can take a PASS on its current head (decision session-tiers, item 2)
                    if lint == "pass":
                        lint_heads_named[n] = lint_head
                if d.get("draft") and lint != "fail":  # a reviewed draft goes ready by `merge --ready` with or without a lint PASS: the coordinator reads the owner's 13:06 CST Nov 20 ruling (after its last review a PR goes ready by `merge --ready` and merges on the first proof of its head) as holding the draft on a lint FAIL only, and an unreadable lint is no finding, so it reads ready
                    state = "ready"
                elif lint != "pass" and not d.get("draft") and _m.rollup_green(h, n, sha):  # CI proved this head, so the join skips the lint (lint_check). A draft reads no head checks
                    why = f"{why}; lint skipped: {_m.ROLLUP_JOB} is green on {sha[:9]}, so CI already proved this head"
                elif lint != "pass":  # a done record is not ready without the lane's lint at this head (decision lanes-run-no-full-ci-job)
                    row["lint"], lint_words[n] = False, lint
                    dropped = lint == "none" and read(lambda found: found)[0] == "pass"  # a PASS names or carries to the head, and counted_lints left it out
                    state, why = _m.LINT_NOT_READY[lint][0], f"{_m.LINT_NOT_READY[lint][1]}.{_m.LINT_NOT_READY[lint][2] if dropped else ''} {_m.PROOF_WAYS.format(n=n)}"
            ci = "draft, no run" if d.get("draft") else "not read" if getattr(h, "hint_days", None) else h.head_state(n, sha=sha)  # the queue hint prints no line, so it reads no CI
            if facts is not None and bodies:
                facts[n] = (log_state, rows[n][-1][1])
        label = pr_event_label(row)
        if label and not getattr(h, "hint_days", None):  # a label act ages from the label's last `labeled` event; the queue hint reads no age
            stamps = [gh_epoch(e.get("created_at")) for e in h.pages(f"issues/{n}/events")
                      if e.get("event") == "labeled" and (e.get("label") or {}).get("name") == label]
            row["label_at"] = max((t for t in stamps if t is not None), default=None)
        act, owner, age, red = pr_next_act(row, now)
        acts[n] = [act, owner, age, red, based]
        if act in ("batch", "lane lint", "merge --ready") or act.startswith("in #"):  # each waits from a done record
            longest = max(longest, age)
        lines.append((n, f"#{n} {d['head']['ref']} {sha[:9]} {state}: {why}", ci))
    for n, got in acts.items():  # blocked on #N is red while #N is red; a loop of blocks has no one to move it
        if got[0].startswith("blocked on"):
            seen, at = {n}, got[4]
            while acts[at][0].startswith("blocked on") and acts[at][4] not in seen:
                seen.add(at)
                at = acts[at][4]
            got[3] = acts[at][0].startswith("blocked on") or acts[at][3]
    rows_out = {n: {"number": n, "act": got[0], "owner": got[1], "ageHours": round(got[2], 1), "red": bool(got[3]),
                    "blockedOn": got[4] if got[0].startswith("blocked on") else None, "lint": lint_words.get(n), "lintHead": lint_heads_named.get(n)} for n, got in acts.items()}  # after the fix-up above: the one source of the lines and the JSON
    if ledger is not None:
        ledger.extend(rows_out[n] for n in sorted(rows_out))
    out = [f"{head}; next: {rows_out[n]['act']}, owner {rows_out[n]['owner']}, age {rows_out[n]['ageHours']:.1f}h{', RED' if rows_out[n]['red'] else ''}; CI {ci}" for n, head, ci in lines]
    totals = [f"longest wait from a done record: {longest:.1f}h", f"open PRs with no next act: {sum(1 for a in acts.values() if a[0] == 'none')}"]
    return out + ([f"no record: {', '.join(bare)}"] if bare else []), pulls, totals

RELEASE_LINT_OK = ("PASS", "UNKNOWN-AT-CAP")  # an unknown at the lint cap is no defect found
RELEASE_LINT_UNKNOWN_NOTE = " (lint unknown at cap)"  # the suffix of a PASS line whose lint is UNKNOWN-AT-CAP

RELEASE_READ_ERRORS = (_m.Stop, ValueError, KeyError, TypeError, OSError, _m.subprocess.TimeoutExpired)  # OSError: gh or git missing; TimeoutExpired: sh's cap on a slow call

def release_check(root, h, numbers, lints, root_why=None, cfgrel=None):
    """-> (lines, ok) of `merge --release-check`: one line per number in `numbers`, in order: `#N PASS`, or `#N FAIL: ` and the reasons joined by
    `; `; a PASS whose lint is UNKNOWN-AT-CAP reads `#N PASS (lint unknown at cap)`. A check that cannot run is a reason (`unknown (...)`), and every
    number gets a line, so a missing line cannot read as a pass. `lints` maps a number to the (sha, verdict) of the lint the caller reports. The checks:
    the pull request is open; its newest review record is done at the live head
    (live_review_state, as `--reviewed` reads it); that record is unedited (created_at equals updated_at); the lint ran on the live head and its verdict is PASS or UNKNOWN-AT-CAP;
    the merge with the base tip is clean; and a base that is not the default branch is the head of a pull request in the call that passes.
    `root_why` says why the checkout root could not be read; then no check runs, and each number's one reason is that unknown.
    A claim commit on the reviewed head carries the record to the live head (claim_only, with the stamp config `cfgrel`, DEFAULT_CONFIG when None, as
    main calls it). The lint carries by a claim chain, clean merges of main with or without a claim chain after them, or, when the body names a source (replaces_source), an equal tree
    (lint_carried, the one home), as `--reviewed` reads it; a lint that does not carry, an unreadable merge-tree too, reads
    `the lint ran on <sha>, not the live head <sha>`.
    Cost: one `pulls/N` read per number and one list read of the repo's comments since the oldest of them (every page), one fetch per distinct
    base, one merge-tree per open number (it writes tree objects, never a ref), and a fetch of a pull request head the clone lacks. A number
    that reads a record from its source (carries_by_tree) and whose tree differs from the source Head's adds one fetch of main a run, and
    four git rev-parse starts and one git merge-tree start per carry read. No new process kept, file or timer."""
    numbers = list(dict.fromkeys(numbers))  # a number given twice gets one line, at its first position
    infos, own, fetched, cfgrel = {}, {}, {}, cfgrel or _m.DEFAULT_CONFIG
    for n in numbers if root_why is None else ():
        try:
            infos[n] = h.pr(n)
        except RELEASE_READ_ERRORS as e:
            own[n] = [_m.unknown_reason(e)]
    if root_why is not None:
        own = {n: [_m.unknown_reason(root_why)] for n in numbers}
    live = {n: i for n, i in infos.items() if i["state"] == "OPEN"}
    for n, i in infos.items():
        if n not in live:
            own[n] = [f"the pull request is {i['state'].lower()}, not open"]
    records, records_why = {}, None
    if live:
        try:
            records = h.review_records(min(i["created"] or "1970-01-01T00:00:00Z" for i in live.values()))
        except RELEASE_READ_ERRORS as e:
            records_why = _m.unknown_reason(e)
    try:
        default, default_why = (_m.default_branch(root) if live else None), None  # read only for an open number's base
    except RELEASE_READ_ERRORS as e:
        default, default_why = None, _m.unknown_reason(e)
    for n, i in live.items():
        out = [records_why] if records_why else []
        if not records_why:
            rows = records.get(n)
            source = _m.replaces_source(n, i["body"]) if not rows else None
            carried = _m.live_review_state(h, None, i["head"], default, cfgrel, source=source) if source else ("none", "")
            if not rows and carried[0] == "none":
                out.append("no review record")
            elif not rows:  # a record carried from the source by tree: it reads as at its Head, and must be unedited as any record
                if carried[0] != "done":
                    out.append(carried[1])
                try:
                    got = _m.carry_source(h, source, i["head"], default)
                except (_m.Stop, _m.subprocess.TimeoutExpired, OSError):
                    got = None
                created, updated = got[1][1:] if got else (None, None)
                if created is None or updated is None:
                    out.append(_m.unknown_reason("the carried review record gave no timestamps"))
                elif created != updated:
                    out.append("the newest review record was edited after it was posted")
            else:
                body, created, updated = rows[-1]  # only the newest record counts
                rec = _m.parse_review(body)
                rec = rec if rec and rec["n"] == n else None
                before = _m.own_records(n, [r[0] for r in rows[:-1]])
                state, why = _m.live_review_state(h, rec, i["head"], default, cfgrel, before) if default else _m.review_state(rec, i["head"], before)  # no default branch read: no walk, the why of that read follows below
                if state != "done":
                    out.append(why)
                if created is None or updated is None:
                    out.append(_m.unknown_reason("the newest review record gave no timestamps"))
                elif created != updated:
                    out.append("the newest review record was edited after it was posted")
        if lints.get(n) is None:
            out.append("no lint verdict was given")
        elif lints[n][0] != i["head"] and not _m.lint_carried(root, cfgrel, i["base"], n, [lints[n][0]], i["head"], h,
                                                           [lints[n][0]] if _m.replaces_source(n, i["body"]) else ()):
            out.append(f"the lint ran on {lints[n][0][:9]}, not the live head {i['head'][:9]}")
        elif lints[n][1] not in RELEASE_LINT_OK:
            out.append(f"lint {lints[n][1]}")
        try:
            clash = _m.merge_reason(root, n, i["base"], i["head"], fetched)
        except (OSError, _m.subprocess.TimeoutExpired) as e:
            clash = _m.unknown_reason(e)
        if clash:
            out.append(clash)
        own[n] = out

    def reasons(n, trail=()):
        out = list(own[n])
        if n in live:
            base = live[n]["base"]
            if default_why:
                out.append(default_why)
            elif base != default:
                owner = next((m for m, i in sorted(infos.items(), key=lambda kv: kv[0] not in live) if i["branch"] == base), None)  # an open pull request on that head, else a closed one
                if owner is None:
                    out.append(f"its base {base} is not the default branch, and no pull request with head {base} is in the call")
                elif owner == n or owner in trail:
                    out.append(f"its base pull request #{owner} stacks back on it")
                elif reasons(owner, (*trail, n)):
                    out.append(f"its base pull request #{owner} (head {base}) does not pass")
        return out

    verdicts = [(n, reasons(n)) for n in numbers]
    return [f"#{n} FAIL: {'; '.join(why)}" if why else f"#{n} PASS" + (RELEASE_LINT_UNKNOWN_NOTE if lints[n][1] == "UNKNOWN-AT-CAP" else "")
            for n, why in verdicts], not any(why for _, why in verdicts)
