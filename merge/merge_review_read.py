"""The review log readers' family of the merge tool (decision merge-split-by-family): the lane-lint comment and its verdict, the state of a review record at the live head, and the carry of a record or a lint to a later head.

merge/merge.py loads this file at its end, by path, as a new module for each copy of merge.py (`load_family`), so two copies of merge.py hold two copies of this code. It keeps each name here: `name = _rr.name`.
Each name that merge.py binds is read here as `_m.<name>` and never imported. `_m` is a view of that copy's own globals, set before this file runs. A patch of merge.<name> then reaches this code, and no copy reads another's names.
A name defined here is called here by its own name, so a test patches it as merge._rr.<name>; merge.py's own callers read the rebound merge.<name>.
This file never imports merge: under the guard the merge module is named merge_tool, so that import would load a second copy.
"""
_m = globals()["_m"]  # set by merge.py's load_family before this file runs; read as a global so that a static check sees it bound

LINT_READY_LINE = "Ready checks: PASS"  # the last line of a lane-lint PASS whose lint also ran the repo's merge.readyChecks

def lint_body(n, head, result="PASS", ready=False, linted=None):
    """-> the lane-lint comment text: the marker, the pull request, the head of the result, and the result, one per line. `ready`: the ready checks ran too (LINT_READY_LINE).
    `linted`: the earlier head the lane lint read, when its PASS only carries to `head`."""
    return "\n".join([_m.LANE_LINT_MARKER, f"PR: #{n}", f"Head: {head}", f"Result: {result}", *([f"Linted head: {linted}"] if linted else []),
                      *([LINT_READY_LINE] if ready else [])]) + "\n"

def post_lint(host, n, body, unread, again):
    """Post the lane-lint comment `body` on #`n` as the owner. -> [] when it is posted, else the lines that say it is not: the reason, `unread` (what that costs),
    the command `again`, and the comment to post by hand. Cost: one comment."""
    host.post_as = _m.GH_DEFAULT_LOGIN  # only the owner's logins count as a PASS; a 404 retries as the fallback login; a fake host takes the attribute and ignores it
    try:
        host.post_comment(n, body)
    except _m.Stop as e:
        return [f"merge: the lane-lint comment was not posted on #{n}: {' '.join(str(e).split())} {unread} Run `{again}` again, or post this comment on #{n} as the repo's owner:",
                *body.splitlines()]
    finally:
        host.post_as = None  # a later comment is no PASS: it never carries the owner's token
    return []

def ready_line_owed(root, base, cfgrel, head=None, branch=None, memo=None):
    """True when a lane-lint PASS counts only with LINT_READY_LINE: the repo's requiredChecks is "none" (the base's, or a setup head's own stamp) and its base declares
    merge.readyChecks (decision private-repos-no-ci). A config read that fails is a Stop. `memo` ({base: merge block}) keeps one base read for a caller that asks about many pull requests.
    Cost: load_config's (one fetch of the base) once per base and memo; where the base declares readyChecks and is not "none", head_none_stamp's reads on each call, with a fetch of `branch` when the head is not local."""
    memo = {} if memo is None else memo
    if base not in memo:
        with _m.contextlib.redirect_stdout(_m.io.StringIO()):  # load_config says its defaults; two fields are read here
            memo[base] = _m.load_config(root, base, cfgrel, " " + _m.LANE_LINT_CITE)["merge"]
    cfg = memo[base]
    return bool(cfg.get("readyChecks")) and (cfg.get("requiredChecks") == "none" or _m.head_none_stamp(root, head, cfgrel, branch, base) is not None)  # glossary-ok: the existing merge function that reads a head's stamp.json, not a Verified line

def counted_lints(bodies, root, cfgrel, base, head=None, branch=None, memo=None):
    """-> the lane-lint comments of `bodies` that count: the one filter for every reader of a PASS (the live head, a carried head, a replaced source, `--reviewed` and `--audit-prs`).
    Where ready_line_owed holds, a PASS without LINT_READY_LINE is dropped. No config is read when no body is such a PASS. A config read that fails is a Stop."""
    unsaid = [b for b in bodies if "Result: PASS" in b.splitlines() and LINT_READY_LINE not in b.splitlines()]
    if not unsaid or not ready_line_owed(root, base, cfgrel, head, branch, memo):
        return bodies
    return [b for b in bodies if b not in unsaid]

def lint_state(bodies, head):
    """-> "pass", "fail", "unknown" or "none": what the newest lane-lint comment of `bodies` (oldest first) that names `head` says. A comment for
    another head never counts. "unknown": that comment has no readable Result line. "none": no comment names `head`."""
    for body in reversed(bodies):
        lines = body.splitlines()
        if f"Head: {head}" in lines:
            got = [m.group(1) for m in (_m.re.fullmatch(r"Result: (PASS|FAIL)", l) for l in lines) if m]
            return got[0].lower() if got else "unknown"
    return "none"

def lint_heads(bodies):
    """-> the distinct heads the lane-lint comments of `bodies` (oldest first) name, newest first."""
    seen = []
    for body in reversed(bodies):
        seen += [m.group(1) for m in (_m.re.fullmatch(rf"Head: ({_m.REVIEW_SHA})", l) for l in body.splitlines()) if m and m.group(1) not in seen]
    return seen

def lint_passed(bodies):
    """-> the heads of lint_heads(bodies) whose newest lane-lint comment is a PASS."""
    return [x for x in lint_heads(bodies) if lint_state(bodies, x) == "pass"]

LINT_NOT_READY ={"none": ("no lint", "no lane-lint PASS names this head",
                          f" A lane-lint PASS comment does not count, because it lacks the line `{LINT_READY_LINE}`."),  # the third: counted_lints left a PASS out
                 "fail": ("lint fail", "the lane-lint at this head is FAIL"),
                  "unknown": ("lint unknown", "the lane-lint comment for this head has no readable Result")}  # lint_state -> (state word, why, ...)

def review_round_model(n):
    """-> the model word a reviewer's round `n` (a number up to REVIEW_LAST_ROUND, or REVIEW_FIX_ROW) runs: the model record's round row, read through the guard's
    reader (hooks/guard_agent_spawn.py role_round_table), else the guard's fallback.
    Reads the record once per call; the guard is imported here because it loads the whole guard set, and only the review record needs it."""
    import guard as hook_guard
    rounds = hook_guard.role_round_table(hook_guard.pointer_checkout())
    return hook_guard.role_round_model(rounds, _m.REVIEW_ROLES[0], str(n))

def review_policy():
    """-> (owed, last, net) for any change: the model record's review row, read through the guard's reader
    (hooks/guard_review_policy.py review_policy_table), else REVIEW_POLICY_FALLBACK. owed is the round a PASS must reach, last the final round, net true when
    a failed final round still owes its net value. Reads the record once per call, like review_round_model."""
    import guard as hook_guard
    return hook_guard.review_policy(hook_guard.review_policy_table(hook_guard.pointer_checkout()))

def review_state(rec, head, earlier=()):
    """-> (state, why) of a parsed record against the PR's live `head`. States: bad (rec is None), stale, done, open.
    `earlier` is this pull request's earlier parsed records, oldest first. A record with no round line carries the last design-reviewer line of the
    newest earlier record that holds one (last_design_line), so a fix verifier alone cannot read done over a design reviewer FAIL or PARTIAL.
    The done rules follow roles-review-cap-three and the decision pr-review-record: a passing round, or a passing sonnet fix verifier, ends
    the review for every change, with no net value owed. The last round is all PASS, or a fix verifier PASS counts as
    that round passing (every fix verifier runs on sonnet), and the last design-reviewer line (by position, across all rounds) is PASS
    or absent; or the row owes no round and none is recorded. The rounds a pass must reach, the final round and whether net value is owed
    come from the one review row (review_policy: the model record's second table, decision agent-model-cap); a docs-only record owes no round, and a failed last round owes the row's net value as for every change.
    A Net value of negative is open and never done, whatever the rounds say, and nothing lifts it: a head that makes main worse on net does not land, and its fix is a new
    pull request (decision hold-unsafe-after-round-3). A record with a round above REVIEW_LAST_ROUND (an old form) is open, whatever it says.
    A design-reviewer FAIL or PARTIAL as the last such line keeps the PASS path open, and the why of a final-round done names it.
    A failed round is open. A failed final round (the row's last) is done when the row owes no net value, or
    when Net value is zero or positive, and open while a row that owes its net value has none.
    A fix verifier (rec["fix"], decision hold-unsafe-after-round-3) is not a round and is read after the negative net value rule. A FAIL is open, whatever the
    rounds say, and its why names the next round (review_next_round), or none left after the final round, or, when review had passed past its first round and short of its last
    (failed_after_pass), a new pull request. A non-sonnet fix verifier is open.
    A PASS counts as the last recorded round passing, even when that round failed. With no round recorded it is done when the row owes a
    round after a pass (the fix verifier is the first passing reviewer), and open when the row owes none."""
    if rec is None:
        return "bad", "the newest record does not parse"
    if rec["head"] != head:
        return "stale", f"the record is for head {rec['head'][:9]}"
    if rec["net"] == "negative":
        return "open", "net value is negative, so this head does not land: land the part that works and put the rest in a new pull request with its own three rounds"
    rounds = rec["rounds"]
    top = max((i for i, *_ in rounds), default=0)
    if top > _m.REVIEW_LAST_ROUND:
        return "open", (f"there is no round {top} (decision hold-unsafe-after-round-3): post rounds 1-{_m.REVIEW_LAST_ROUND} in one record with the net value "
                        "that a fresh judge and a fresh refuter give")
    design = _m.last_design_line([*earlier, rec] if not rounds else [rec])  # the last design-reviewer line, by position; a record with no round line walks back
    bad = design if design and design[1] != "PASS" else None
    note = f"; the {_m.REVIEW_ROLES[1].replace('-', ' ')} in round {bad[0]} is {bad[1]}" if bad else ""
    fix = rec.get("fix")
    owed, last, net_owed = review_policy()  # the model record's one review row
    if fix and fix[3] != "PASS":
        nxt = _m.review_next_round(rec, earlier, last)
        if _m.failed_after_pass([*earlier, rec], last):
            return "open", ("the fix verifier failed after review had passed, so this pull request owes no further round: land what works, and what still fails "
                            "goes into a new pull request, which starts at round 1")
        return "open", (f"the fix verifier failed, so the next round is round {nxt}, a fresh review of the live head, which a clean merge of main does not replace"
                        if nxt else f"the fix verifier failed after round {last}, the last round, so no round is left: land what works, and what still fails goes into a new pull request in a new lane at round 1")
    fix_model = review_round_model(_m.REVIEW_FIX_ROW) if fix else None
    if fix and fix[2].lower() != fix_model:
        return "open", f"the fix verifier must run on {fix_model}, not {fix[2]}"
    if rec["kind"] == "docs-only":  # the exemption lives here, not in the row (owner page item 1065 asks whether it stays): it owes no round, but a failed last round owes its net value as for every change
        owed = 0
    if fix and not top and not owed:
        return "open", "the fix verifier passed, but no round is recorded"
    top_pass = all(v == "PASS" for i, _, _, v in rounds if i == top)
    reached = top and (fix or top_pass)  # a fix PASS, read here, counts as round `top` passing
    passed = (reached and top >= owed) or bool(fix and not top)  # a pass below the rounds the row owes does not end the review; a fix verifier PASS with no round is the first passing reviewer
    # the why keeps a failed round in view, so a fix PASS never reads as a passed round
    lead = "the fix verifier passed" if not top else f"round {top} is FAIL, and the fix verifier passed" if fix and not top_pass else f"round {top} passed"
    if passed and not bad:  # a passing round or fix verifier ends the review (owner item 741)
        return "done", lead
    if top >= last:  # a passing final round is done above, so this reads a failed one
        if not net_owed:
            return "done", f"round {last} is done, no net value owed" + note
        if rec["net"] in ("zero", "positive"):
            return "done", f"round {last} is done, net value {rec['net']}" + note
        if bad and (fix or all(v == "PASS" for i, role, _, v in rounds if i == top and role == _m.REVIEW_ROLES[0])):  # the reviewer passed and the design reviewer did not
            return "open", f"{lead}, but the {_m.REVIEW_ROLES[1].replace('-', ' ')} in round {bad[0]} is {bad[1]}"
        return "open", f"round {last} is done, and its net value is owed"
    if passed:
        return "open", f"{lead}, but the {_m.REVIEW_ROLES[1].replace('-', ' ')} in round {bad[0]} is {bad[1]}"
    if reached:
        return "open", f"{lead}, but the review row owes {owed} rounds"
    if not rounds and not owed:
        return "done", "no round owed for a docs-only change"
    return "open", f"round {top} is not passed" if top else "no round is recorded"

def older_start_record(earlier, base, rounds):
    """-> the newest parsed record in `earlier` (oldest first, None for an unparseable one) that names `base` as its Head, when `base` may start a fix
    verifier although it is not the newest record's Head (decision pr-review-record, the --fix-check order), else None. It is None when no record names
    `base`; when a later record is unparseable, does not read done (a failed round of another head counts), or holds a FAIL Fix check from any head;
    or when `rounds` (the new record's) do not carry every round line of every record that names `base`. The caller has already refused an
    unparseable newest record. Reads no host."""
    named = [i for i, e in enumerate(earlier) if e and e["head"] == base]
    if not named:
        return None
    i = named[-1]
    if any(e is None or (e["fix"] and e["fix"][3] == "FAIL") or review_state(e, e["head"])[0] != "done" for e in earlier[i + 1:]):
        return None
    return earlier[i] if all(r in rounds for j in named for r in earlier[j]["rounds"]) else None

def pr_had_head(h, head, live, base):
    """True when `head` is a head the pull request had before its live head `live`: a commit on `live`'s first-parent line (a push, or a clean merge of
    main, each leaves the earlier head first) that the base `base` does not hold. The walk reads each commit's parents (commit_read) and whether the base holds
    it (holds_head_gh) and stops at the first commit the base holds, or after REVIEW_MERGE_WALK commits. A force-pushed head is on no such line, so it reads False.
    A failed read raises Stop. Cost: two reads per commit walked."""
    sha = live
    for _ in range(REVIEW_MERGE_WALK):
        if h.holds_head_gh(sha, base):
            return False
        if sha == head:
            return True
        parents, _tree = h.commit_read(sha)
        if not parents:
            return False
        sha = parents[0]
    return False

REVIEW_MERGE_WALK = 50  # the most commits (clean merges of main) clean_merges_after walks between a record's head and the live head

def merge_state(h, parents, tree, root=None):
    """-> (state, why): how the merge commit whose parents are `parents` and whose tree is `tree` relates to git's own merge of them (merge_tree,
    run in the host's checkout). States: "clean" (git's merge is clean and has exactly `tree`), "edited" (clean, and `tree` differs), "conflicted"
    (git's merge conflicts, so a hand edit is expected) or "unknown" (a parent the checkout lacks after one fetch, a git that cannot run the merge,
    or no tree named), never read as clean or conflicted. `why` is one line for "unknown", else "". When a parent is missing, the first call of a
    run makes one fetch_branch_heads (a branch head that a main-only checkout lacks); a fork's head is on no branch of origin, so it stays unknown.
    `root` is the checkout to read in, else the host's."""
    root = root or h.cwd or "."
    if _m.missing_commits(root, *parents) and getattr(h, "heads_fetch", None) is None:
        h.heads_fetch = _m.fetch_branch_heads(root)
    state, merged, files = _m.merge_tree(root, *parents)
    if state == "unknown":
        fetched = getattr(h, "heads_fetch", None)
        failed = f"; git fetch origin failed: {' '.join(fetched[1].split())[:200]}" if fetched and fetched[0] else ""
        return "unknown", files[0] + failed
    if state == "conflict":
        return "conflicted", ""
    if not tree:
        return "unknown", f"the commit read names no tree for the merge of {', '.join(p[:9] for p in parents)}"
    return ("clean" if merged == tree else "edited"), ""

def clean_merges_after(h, head, live, base=None, claims=None, root=None, merges_only=False):
    """True when every commit after `head`, up to the live head `live`, is a clean merge of main. A clean merge of main has two
    parents, a second parent main holds (Host.holds_head_gh, main being `base`, else the host's base), and git's clean merge of its parents as its tree
    (merge_state). `claims`, the stamp config path: a one-parent claim commit also counts (claim_only, read in the host's checkout). `root` is the checkout every git read runs in, else the host's (h.cwd).
    `merges_only` (the lane lint's carry, lint_carried) drops the claim route: a commit with one parent ends the walk False (lint_carrying_head walks only to the newest merge and judges what is above it with claim_only).
    A claim counts because the merge tool's own claim moves the reviewed head by exactly that. The walk follows first parents from `live` and must reach `head` within
    REVIEW_MERGE_WALK commits. A commit with one parent (an empty commit too), a merge of three, a merge of a branch main lacks, an edited or conflicted merge, a
    longer walk and a head that is never reached are all False. A failed read, a commit read that names no tree, and a merge git cannot read
    (merge_state "unknown") raise Stop: unknown, never False and never True.
    Cost: one commit read per commit walked (each sha read once); one holds_head_gh compare (one gh call) and one merge_state per merge commit (four rev-parse starts and one
    merge-tree start); and at most one fetch_branch_heads a run (merge_state's, for a commit the checkout lacks), with or without `merges_only`."""
    sha, read, root = live, {}, root or h.cwd or "."

    def commit(s):
        if s not in read:
            read[s] = h.commit_read(s)
        return read[s]

    for _ in range(REVIEW_MERGE_WALK):
        if sha == head:
            return True
        parents, tree = commit(sha)
        if merges_only:
            pass
        elif claims and len(parents) == 1 and _m.claim_only(root, claims, base or h.base, parents[0], sha):
            sha = parents[0]
            continue
        if len(parents) != 2 or not h.holds_head_gh(parents[1], base or h.base):  # a one-parent commit, even an empty one, is no merge of main
            return False
        state, why = merge_state(h, parents, tree, root)
        if state == "unknown":
            raise _m.Stop(why + " " + _m.REVIEW_CITE)
        if state != "clean":
            return False
        sha = parents[0]
    return sha == head  # the head after the last commit the walk may read: REVIEW_MERGE_WALK commits reach it, one more does not

REPLACES_LINE = _m.re.compile(r"(?im)^[ \t]*(?:Replaces|Carries)[ \t]+#(\d+)[ \t\r]*$")  # a body line that names the source of a replacement pull request

def replaces_source(n, body):
    """-> the number of the pull request that the body of pull request `n` names as its source, or None. The source is the one number on a
    `Replaces #M` or `Carries #M` line (a line of its own, any case). None when no line names one, when the lines name two different numbers
    (never a guess), and when the number is `n` itself."""
    found = {int(m) for m in REPLACES_LINE.findall(body or "")}
    return found.pop() if len(found) == 1 and n not in found else None

def tree_of(h, sha):
    """-> the tree id of the commit `sha`: one commit read (Host.commit_read, so the commits API, never a head sha compared). A commit read that names no
    tree raises Stop, as a failed read does, so the caller reads unknown and never a match."""
    tree = h.commit_read(sha)[1]
    if not tree:
        raise _m.Stop(f"the commit read of {sha[:9]} names no tree {_m.READ_CITE}")
    return tree

def same_tree(h, a, b):
    """True when the commits `a` and `b` hold one tree: one commit read each (tree_of)."""
    return tree_of(h, a) == tree_of(h, b)

CARRY_BY_TREE, CARRY_BY_MERGE = "tree", "merge"  # how a record carried (carries_by_tree)

def fetch_main_once(h, root, main):
    """Bring refs/remotes/origin/<main> to the remote's current tip with one `git fetch origin <main>` a run, its (code, output) kept on h.main_fetch. A fetch
    that exits non-zero raises Stop on this call and on every later call of the run, with no new fetch. A fetch that raises TimeoutExpired or OSError
    passes that error to the caller and leaves h.main_fetch None, so the next call fetches again. Either way a stale local ref is never read as main's tip.
    Cost: one fetch a run, or one more after each fetch that raised."""
    if getattr(h, "main_fetch", None) is None:
        h.main_fetch = _m.git(root, "fetch", "-q", "origin", f"+refs/heads/{main}:refs/remotes/origin/{main}")
    code, out = h.main_fetch
    if code:
        raise _m.Stop(f"git fetch origin {main} failed, so main's tip is unknown: {' '.join(out.split())[:200]} {_m.READ_CITE}")

def carries_by_tree(h, rec_head, live, main):
    """-> how a record at `rec_head` carries to the live head `live`, or None when it does not: CARRY_BY_TREE when the two hold one tree (same_tree),
    else CARRY_BY_MERGE when the tree of `live` is exactly git's clean merge of `rec_head` and main's current tip (merge_state "clean", run against
    refs/remotes/origin/<main> in the host's checkout after fetch_main_once; never the first parent of `live`). `main` is the branch name, or a function
    that returns it: it is read only when the trees differ, so an equal tree carries with no default branch read. An edited or conflicted merge
    carries nothing. A merge git cannot read (a commit the checkout lacks after merge_state's one fetch, a git without merge-tree --write-tree), a fetch
    of main that exits non-zero, no `main` and a commit read that names no tree raise Stop, so the caller reads unknown, never None. A fetch of main
    that times out or cannot start raises that error (fetch_main_once).
    The one home of the carry; the lane lint stays equal-tree (lint_carried). Cost: two commit reads; when the trees differ also fetch_main_once's one
    fetch a run, then merge_state's reads: four git rev-parse starts and one git merge-tree start per read, plus its one fetch_branch_heads a run when a
    commit is missing."""
    live_tree = tree_of(h, live)
    if tree_of(h, rec_head) == live_tree:
        return CARRY_BY_TREE
    main = main() if callable(main) else main
    if not main:
        raise _m.Stop(f"no default branch is read, so the tip of main is unknown {_m.READ_CITE}")
    root = h.cwd or "."
    fetch_main_once(h, root, main)
    state, why = merge_state(h, (rec_head, f"refs/remotes/origin/{main}"), live_tree)
    if state == "unknown":
        raise _m.Stop(f"git's merge of {rec_head[:9]} and main cannot be read: {why} {_m.READ_CITE}")
    return CARRY_BY_MERGE if state == "clean" else None

def carry_source(h, m, live, main):
    """-> (rec, row, how) of the newest review record on pull request `m` when it carries to the live head `live` of the pull request that names `m` as its
    source, else None: rec is the parsed record, row its (body, created_at, updated_at) and how what carries_by_tree answers (the tree of its Head equals
    the tree of `live`, or `live` is git's clean merge of that Head and main's current tip). `main` is a branch name or a function that returns one
    (carries_by_tree). A tree that is neither, an unparsable newest record and a record for another number carry nothing. The lane lint is not carried
    here: lint_carried takes equal trees only. A failed read raises Stop. Cost: Host.source_comments, which reads issue `m` once a run, then carries_by_tree's."""
    rows = h.source_comments(m)[0].get(m)
    rec = _m.parse_review(rows[-1][0]) if rows else None
    how = carries_by_tree(h, rec["head"], live, main) if rec and rec["n"] == m else None
    return (rec, rows[-1], how) if how else None

def restart_remedies(h, n, last, head, earlier=()):
    """-> the remedies the refusal of a restarting review record prints, in order. `last` is the newest earlier record on pull request `n`, parsed
    (None when it does not parse, as the fix verifier reads it), `earlier` the parsed records before it (the next round stands on every round they hold, review_next_round) and `head` the head the new record reviews. Carry by tree comes first when the tree of that record's Head equals the tree
    of `head`: a new pull request whose body says `Replaces #n` takes the record by tree (carry_source) and the lane lint by equal tree (lint_carried). When the trees differ and
    that record has no failed fix verifier, a fix verifier on the delta comes next; when it has one, the next round does, unless the earlier records already hold the final round
    (REVIEW_LAST_ROUND): then no round is left and the remedy is the ruling of decision hold-unsafe-after-round-3 alone: land what works, and put what still fails in a
    new pull request with its own three rounds, named in the report. A failed fix verifier after a pass past the first round and short of the last (failed_after_pass) has one
    remedy, whatever the tree: a new pull request, whose review starts over. Otherwise a new branch with a new PR is the last resort. A tree read that
    cannot run offers neither, and says so. Cost: two commit reads (same_tree) when a record exists."""
    steps, unknown = [], ""
    if last and _m.failed_after_pass([*earlier, last], review_policy()[1]):
        return ("The fix verifier failed after review had passed, so this pull request owes no further round: land what works, and put what still fails "
                "in a new pull request, which starts at round 1, and name that pull request in the report.")
    try:
        match = None if last is None else same_tree(h, last["head"], head)
    except (_m.Stop, _m.subprocess.TimeoutExpired, OSError) as e:
        match, unknown = None, f"Whether this head holds the tree the earlier record reviewed is unknown ({' '.join(str(e).split())[:300]}), so no tree-based remedy is offered. "
    if match:
        steps.append(f"First, carry by tree: this head holds the tree the earlier record reviewed, so open a new PR for it whose body has the line `Replaces #{n}`; the record and the lane lint carry to it.")
    elif match is False and last["rounds"] and min(r[0] for r in last["rounds"]) >= _m.REVIEW_LAST_ROUND and not (last["fix"] and last["fix"][3] != "PASS"):  # a fix form that reposts the last round alone is refused (round_three_refusal)
        top = min(max(r[0] for r in last["rounds"]), _m.REVIEW_LAST_ROUND)
        if any(v != "PASS" for i, _, _, v in last["rounds"] if i == top):
            return unknown + (f"Round {top} failed, so no round is left: land what works, put what still fails in a new pull request with its own three rounds, "
                              "which starts at round 1, and name that pull request in the report.")
        steps.append(f"First, the full form: after a fresh review of the whole diff, post rounds 1-{top} in one record with no Fix check line.")
    elif match is False and not (last["fix"] and last["fix"][3] != "PASS"):
        steps.append(f"First, a fix verifier on the delta: post the earlier rounds again, with --fix-check {last['head']}:reviewer:{review_round_model(_m.REVIEW_FIX_ROW)}:PASS, after a reviewer has read only the diff since that head.")
    elif match is False:  # the earlier fix verifier failed: the next round follows it, never a new lane first
        row_last = review_policy()[1]
        nxt = _m.review_next_round(last, earlier, row_last)
        if nxt is None:
            return unknown + (f"The fix verifier failed after round {row_last}, the last round, so no round is left: land what works, put what still fails in a new pull request "
                              "with its own three rounds, which starts at round 1, and name that pull request in the report.")
        steps.append(f"First, the next round: after a fresh reviewer reads the whole diff of this head as round {nxt}, post the earlier rounds again with that round's line and no --fix-check.")
    return unknown + " ".join(steps + ["A new branch with a new PR is the last resort."])

REVIEW_SURVIVAL_UNKNOWN = "whether only clean merges of main follow the reviewed head is unknown"  # the why of a stale record whose clean-merge read could not run

@_m.noting_hung_reads
def live_review_state(h, rec, live, main, claims=None, earlier=(), source=None):
    """-> (state, why) of the parsed record `rec` for the live head `live`: the one home of that read, for `merge --reviewed` (reviewed_read) and the
    lane Stop hook (lint/report_guard.py). It is review_state, except that a stale record whose live head is its Head plus clean merges of main
    (clean_merges_after) reads as it does at its Head (decision pr-review-record). A clean-merge read that cannot run keeps the state stale, and
    the why says REVIEW_SURVIVAL_UNKNOWN and why. Cost: clean_merges_after's, only for a stale record. `main` is the repo's default branch, never the pull request's own base
    (a merge of a stacked pull request's base is no merge of main): the caller names it, because Host.pr rewrites the host's base on every read. The record survives a clean merge of main only,
    and with `claims` (the stamp config path, clean_merges_after's) a claim commit too.
    `source` is the number a replacement pull request names as its source (replaces_source), given only when the pull request has no record of its own
    (`rec` None). Then the newest record on the source carries when its Head and the live head hold one tree, or the live tree is git's clean merge of its
    Head and the tip of `main` (carry_source, carries_by_tree), and reads as it reads at its own Head, so a negative net value and a failed fix verifier stay open:
    a carry changes the head test only (step review-carries-by-tree). Its why says `carried from #M by tree`, and names a clean merge of main when that
    carried it. -> "none" when nothing carries, and "unknown" when the read could not run, never done. Cost: carry_source's."""
    if rec is None and source is not None:
        try:
            got = carry_source(h, source, live, main)
            rows = h.source_comments(source)[0].get(source) or []  # cached by carry_source: the source's records, whose earlier ones the walk back reads
        except (_m.Stop, _m.subprocess.TimeoutExpired, OSError) as e:
            return "unknown", f"whether the record of #{source} carries by tree is unknown ({' '.join(str(e).split())[:300]})"
        if got is None:
            return "none", f"no record of #{source} carries to this head by tree"
        state, why = review_state(got[0], got[0]["head"], own_records(source, [r[0] for r in rows[:-1]]))
        how = "by tree, as a clean merge of main into its Head" if got[2] == CARRY_BY_MERGE else "by tree"
        return state, f"carried from #{source} {how}; {why}"
    state, why = review_state(rec, live, earlier)
    if state != "stale":
        return state, why
    try:
        if not clean_merges_after(h, rec["head"], live, main, claims):
            return state, why
    except (_m.Stop, _m.subprocess.TimeoutExpired, OSError) as e:
        return state, f"{why}; {REVIEW_SURVIVAL_UNKNOWN} ({' '.join(str(e).split())[:300]})"
    state, why = review_state(rec, rec["head"], earlier)
    return state, why + "; the head is the reviewed head plus clean merges of main"

def lint_carried(root, cfgrel, base, n, passed, live, h=None, source_passed=()):
    """True when a lane-lint PASS on one of the heads `passed` holds for the live head `live` of pull request `n`: lint_carrying_head names a head."""
    return lint_carrying_head(root, cfgrel, base, n, passed, live, h, source_passed) is not None

def lint_carrying_head(root, cfgrel, base, n, passed, live, h=None, source_passed=(), unread=None):
    """-> the first head of `passed` (else of `source_passed`) whose lane-lint PASS holds for the live head `live` of pull request `n`, None when none does; lint_carried is its yes or no, and a reviewed draft's row
    names the head (reviewed_read). Three forms carry it, and the second may be followed by the first. Claim chain: every commit after the
    PASS is a claim (claim_only, against `base`). Clean merge of main (a lane-lint PASS carries across one, since a clean merge adds no lane change to lint):
    every commit after the PASS, up to `live`, is a clean merge of main, read by clean_merges_after with `merges_only`, through `h`: two parents, the second on main, and git's
    own merge of the parents as the tree. A claim chain may follow those merges (ruling own-868-a-lift-carry-limit), proved against `base` as the direct form is: the newest first-parent merge
    splits the range, the walk judges up to it and claim_only judges above it. A claim before a merge (merge, claim, merge too), a merge with any other change, a conflict-resolved merge, a tree that differs from git's own
    merge and a merge git cannot read are not carried. Main is the repo's default branch (default_branch), never `base`, the pull request's own base: a merge of a stacked pull
    request's base is no merge of main. This form needs no stamp kinds, and without `h` it does not read. Equal tree: a PASS on a head of `source_passed` (the passes of the source a
    replacement names, replaces_source) holds when its tree equals the tree of `live` (same_tree, through `h`; step review-carries-by-tree). The lane lint carries no other form.
    The checkout `root` fetches the pull request's head first when it lacks `live`. A read that fails is False: the carry reads
    absent, so the lint reads not carried, never passed. `unread`, when given, gets an entry for each such read (claim_only's own reads excepted). The one home of that carry, for the join (lint_check), `--reviewed` and `--release-check`.
    Cost: one `git rev-list` for each head of `passed`. With no merge after it, the claim chain's git reads (claim_only) and then the walk's reads. With a merge after it, the walk's
    reads up to the newest merge (see clean_merges_after's Cost), and claim_only's reads, when commits follow that merge.
    At most one default_branch read a call, and none when the first head carries by a claim chain with no merge, without `h`, or with `passed` empty: a failed read is kept
    and read as no carry for each later head."""
    unread = [] if unread is None else unread
    if passed:
        if _m.git(root, "cat-file", "-e", f"{live}^{{commit}}")[0]:
            _m.git(root, "fetch", "-q", "origin", f"+refs/pull/{n}/head:refs/remotes/origin/pull/{n}")
        main, main_failed = None, False
        for x in passed:
            top = ""  # the newest first-parent merge after x: "" when there is none, or the read fails
            try:
                c, out = _m.git(root, "rev-list", "--first-parent", "--merges", "--max-count=1", f"{x}..{live}")
                top = "" if c else out.strip()
                if c:
                    unread.append("rev-list")
            except (_m.subprocess.TimeoutExpired, OSError):
                unread.append("rev-list")
            if not top:  # a range with a merge is never a claim chain, so only this case asks
                try:
                    if _m.claim_only(root, cfgrel, base, x, live):
                        return x
                except (_m.Stop, _m.subprocess.TimeoutExpired, OSError):  # a read claim_only cannot make: no carry by this form, and the walk below still reads
                    unread.append("claim chain")
            if h is None or main_failed:
                continue
            try:
                main = main or _m.default_branch(root)
            except (_m.Stop, _m.subprocess.TimeoutExpired, OSError):  # main unread: no merge of main can be proved
                main_failed = True
                unread.append("default branch")
                continue
            try:
                end = top or live  # up to `end` only clean merges of main count, above it only a claim chain
                if clean_merges_after(h, x, end, main, root=root, merges_only=True) and (end == live or _m.claim_only(root, cfgrel, base, end, live)):
                    return x
            except (_m.Stop, _m.subprocess.TimeoutExpired, OSError):  # a read that cannot run proves no carry
                unread.append("merge walk")
    for x in source_passed if h is not None else ():
        try:
            if same_tree(h, x, live):
                return x
        except (_m.Stop, _m.subprocess.TimeoutExpired, OSError):
            unread.append("tree")
            return None
    return None

def source_lint_passed(h, n, body, counted=lambda bodies: bodies, unread=None):
    """-> (source, passed): the source number that the body of pull request `n` names (replaces_source) and the heads that carry a lane-lint PASS on
    it, newest first; (None, []) when it names none. A source read that cannot run gives no heads, which reads as no carry (lint_carried is False).
    `unread`, when given, gets an entry for that failed read. `counted` is the caller's filter of the comments (counted_lints, for the live head's config). Cost: Host.source_comments, once per source a run."""
    m = replaces_source(n, body)
    if m is None:
        return None, []
    try:
        return m, lint_passed(counted(h.source_comments(m)[1].get(m, [])))
    except (_m.Stop, _m.subprocess.TimeoutExpired, OSError):
        if unread is not None:
            unread.append("source comments")
        return m, []

def lint_check(h, n, info, root, cfgrel):
    """A join needs a lane-lint PASS at the live head unless CI proved the head (decision lanes-run-no-full-ci-job): read from the repo's comment list, the one read the
    review record uses. No PASS that names the live head, a FAIL, an unreadable result, or a failed read is a Stop that names the ways to a proof (PROOF_WAYS); a failed read
    is `lane lint unknown`, never a pass. It runs before the lock, so nothing is claimed, pushed or merged. The caller passes info["head"] to confirm as
    linted_head, so a head pushed after this read is refused there. A PASS for an earlier head also counts when it carries to the
    live head by a claim chain, by clean merges of main, or by clean merges of main and then a claim chain, and a PASS on the source a replacement names when its tree equals the live head's (lint_carried,
    the one home); one that does not carry, an unreadable merge-tree too, refuses as `no lane-lint PASS names this head`.
    The lint is skipped for any pull request, a lane PR or a batch integration PR, when the all-jobs-passed rollup (ROLLUP_JOB) is green on info["head"], the sha the
    merge takes: CI proved that head (rule roles-each-layer-proves-once). Green is the verdict of the newest run on that head, and an older run's red row that no newer pass or pending row of the same name clears
    still refuses (rollup_green), because an earlier run's skipped row stays on the head beside a later run's pass. A rollup that is absent, red, pending or skipped in its newest run, green only
    on another sha, or unreadable keeps the need above, for either kind."""
    if _m.rollup_green(h, n, info["head"]):
        _m.say(f"merge: lane lint skipped for #{n}: {_m.ROLLUP_JOB} is green on {info['head'][:9]}, so CI already proved this head.")
        return
    dropped = []
    lint = lint_verdict(h, n, info, root, cfgrel, dropped)
    if lint != "pass":
        unsaid = LINT_NOT_READY[lint][2] if dropped and lint == "none" else ""
        raise _m.Stop(f"#{n} at {info['head'][:9]} is not ready to join: {LINT_NOT_READY[lint][1]}.{unsaid} {_m.PROOF_WAYS.format(n=n)} Then join again. {_m.LANE_LINT_CITE}")

def lint_verdict(h, n, info, root, cfgrel, dropped=None, linted=None, unsaid_counts=False, unread=None):
    """-> "pass", "fail", "unknown" or "none": the lane lint of the live head info["head"], read from the repo's comment list. "pass" also when a PASS for an earlier
    head is carried to it (lint_carried). The one home of that read, for the join (lint_check) and the pending-run lift (lint_proves_head). It does not read the rollup.
    A failed comment read is a Stop that reads `lane lint unknown`, never a pass. `dropped`, when given, gets each comment that counted_lints left out.
    `linted`, when given, gets the earlier head a carried PASS names. `unsaid_counts`: a PASS without LINT_READY_LINE counts too, the read the ready step makes before it adds the line.
    `unread`, when given, gets an entry for each failed read of a carry, so a "none" with an entry is unknown, not absent."""
    try:
        lints = h.issue_comments(info.get("created") or "1970-01-01T00:00:00Z")[1]
    except _m.Stop as e:
        raise _m.Stop(f"lane lint unknown for #{n}: the comments could not be read ({' '.join(str(e).split())}). Run this again when GitHub answers. {_m.PROOF_WAYS.format(n=n)} {_m.LANE_LINT_CITE}")
    memo = {}

    def counted(bodies):
        if unsaid_counts:
            return bodies
        kept = counted_lints(bodies, root, cfgrel, info["base"], info["head"], info.get("branch"), memo)
        if dropped is not None:
            dropped.extend(b for b in bodies if b not in kept)
        return kept
    try:
        own = counted(lints.get(n, []))
    except _m.Stop as e:
        raise _m.Stop(f"lane lint unknown for #{n}: the config of {info['base']} could not be read ({' '.join(str(e).split())}). Run this again. {_m.LANE_LINT_CITE}")
    lint = lint_state(own, info["head"])
    if lint == "none":
        older, carrying = lint_passed(own), None
        if older:
            if not _m.git(root, "fetch", "-q", "origin", f"+refs/heads/{info['branch']}:refs/remotes/origin/{info['branch']}")[0]:
                carrying = lint_carrying_head(root, cfgrel, info["base"], n, older, info["head"], h, unread=unread)
            elif unread is not None:
                unread.append("branch fetch")
        carrying = carrying or lint_carrying_head(root, cfgrel, info["base"], n, [], info["head"], h,
                                                  source_lint_passed(h, n, info.get("body"), counted, unread)[1], unread)
        if carrying:
            if linted is not None:
                linted.append(carrying)
            return "pass"
    return lint

def lint_proves_head(h, n, info, root, cfgrel):
    """True when a lane-lint PASS holds for the live head info["head"] (lint_verdict). Any other verdict, and a failed read, is False and never a Stop: confirm asks it only
    when the head's own run is pending, in the cloud or on a computer, and a False leaves the pending run holding the merge."""
    try:
        return lint_verdict(h, n, info, root, cfgrel) == "pass"
    except _m.Stop:
        return False

def own_records(n, bodies):
    """-> the parsed records among `bodies` that name pull request `n`, in order: the earlier records review_state walks back through."""
    return [e for e in (_m.parse_review(b) for b in bodies) if e and e["n"] == n]
