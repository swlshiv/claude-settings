"""The review log readers' family of the merge tool (decision merge-split-by-family): the lane-lint comment and its verdict, the state of a review record at the live head, and the carry of a record or a lint to a later head.

merge/merge.py loads this file at its end, by path, as a new module for each copy of merge.py (`load_family`), so two copies of merge.py hold two copies of this code. It keeps each name here: `name = _rr.name`.
Each name that merge.py binds is read here as `_m.<name>` and never imported. `_m` is a view of that copy's own globals, set before this file runs. A patch of merge.<name> then reaches this code, and no copy reads another's names.
A name defined here is called here by its own name, so a test patches it as merge._rr.<name>; merge.py's own callers read the rebound merge.<name>.
This file never imports merge: under the guard the merge module is named merge_tool, so that import would load a second copy.
"""
_m = globals()["_m"]  # set by merge.py's load_family before this file runs; read as a global so that a static check sees it bound

def lint_body(n, head, result="PASS"):
    """-> the lane-lint comment text: the marker, the pull request, the head the lint read, and its result, one per line."""
    return "\n".join([_m.LANE_LINT_MARKER, f"PR: #{n}", f"Head: {head}", f"Result: {result}"]) + "\n"

def lint_state(bodies, head):
    """-> "pass", "fail", "unknown" or "none": what the newest lane-lint comment of `bodies` (oldest first) that names `head` says. A comment for
    another head never counts. "unknown": that comment has no readable Result line. "none": no comment names `head`."""
    for body in reversed(bodies):
        lines = body.splitlines()
        if f"Head: {head}" in lines:
            got = [m.group(1) for m in (_m.re.fullmatch(r"Result: (PASS|FAIL)", l) for l in lines) if m]
            return got[0].lower() if got else "unknown"
    return "none"

def hand_off_pass(host, n, info, head):
    """True when a lane-lint PASS comment on pull request `n` names `head`, read as the join reads it. A failed read, no comment, another head and a non-PASS result are False."""
    try:
        lints = host.issue_comments(info.get("created") or "1970-01-01T00:00:00Z")[1]
    except _m.Stop:
        return False
    return lint_state(lints.get(n, []), head) == "pass"

def lint_heads(bodies):
    """-> the distinct heads the lane-lint comments of `bodies` (oldest first) name, newest first."""
    seen = []
    for body in reversed(bodies):
        seen += [m.group(1) for m in (_m.re.fullmatch(rf"Head: ({_m.REVIEW_SHA})", l) for l in body.splitlines()) if m and m.group(1) not in seen]
    return seen

def lint_passed(bodies):
    """-> the heads of lint_heads(bodies) whose newest lane-lint comment is a PASS."""
    return [x for x in lint_heads(bodies) if lint_state(bodies, x) == "pass"]

LINT_NOT_READY ={"none": ("no lint", "no lane-lint PASS names this head"), "fail": ("lint fail", "the lane-lint at this head is FAIL"),
                  "unknown": ("lint unknown", "the lane-lint comment for this head has no readable Result")}  # lint_state -> (state word, why)

def review_round_model(n):
    """-> the model word a reviewer's round `n` (a number, or REVIEW_FIX_ROW) runs: the model record's round row, read through the guard's
    reader (hooks/guard_agent_spawn.py role_round_table), else the guard's fallback. A round past REVIEW_LAST_ROUND reads its own row when the record holds
    one (the guard reads the same row for a `Round N of 3` brief), else the last round's row.
    Reads the record once per call; the guard is imported here because it loads the whole guard set, and only the review record needs it."""
    import guard as hook_guard
    rounds = hook_guard.role_round_table(hook_guard.pointer_checkout())
    if not isinstance(n, int):
        return hook_guard.role_round_model(rounds, _m.REVIEW_ROLES[0], n)
    return (hook_guard.role_round_model(rounds, _m.REVIEW_ROLES[0], str(n))
            or hook_guard.role_round_model(rounds, _m.REVIEW_ROLES[0], str(min(n, _m.REVIEW_LAST_ROUND))))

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
    pull request (decision hold-unsafe-after-round-3). A design-reviewer FAIL or PARTIAL as the last such line keeps the PASS path open, and the why of a final-round done names it.
    A failed round is open. A failed final round (the row's last, or the granted one past it) is done when the row owes no net value, or
    when Net value is zero or positive, and open while a row that owes its net value has none.
    A fix verifier (rec["fix"], decision hold-unsafe-after-round-3) is not a round and is read after the negative net value rule. A FAIL is open, whatever the
    rounds say, and its why names the next round (review_next_round), or none left after the final round. A non-sonnet fix verifier is open.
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
    design = _m.last_design_line([*earlier, rec] if not rounds else [rec])  # the last design-reviewer line, by position; a record with no round line walks back
    bad = design if design and design[1] != "PASS" else None
    note = f"; the {_m.REVIEW_ROLES[1].replace('-', ' ')} in round {bad[0]} is {bad[1]}" if bad else ""
    fix = rec.get("fix")
    owed, last, net_owed = review_policy()  # the model record's one review row
    final = last + bool(rec.get("grant"))  # the row's last round, or a granted round after it, is the final round
    if fix and fix[3] != "PASS":
        nxt = _m.review_next_round(rec, earlier, last)
        return "open", (f"the fix verifier failed, so the next round is round {nxt}, a fresh review of the live head, which a clean merge of main does not replace"
                        if nxt else f"the fix verifier failed after round {final}, the last round, so no round is left: land what works, and what still fails goes into a new pull request in a new lane at round 1")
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
    if top >= final:  # a passing final round is done above, so this reads a failed one
        if not net_owed:
            return "done", f"round {final} is done, no net value owed" + note
        if rec["net"] in ("zero", "positive"):
            return "done", f"round {final} is done, net value {rec['net']}" + note
        if bad and (fix or all(v == "PASS" for i, role, _, v in rounds if i == top and role == _m.REVIEW_ROLES[0])):  # the reviewer passed and the design reviewer did not
            return "open", f"{lead}, but the {_m.REVIEW_ROLES[1].replace('-', ' ')} in round {bad[0]} is {bad[1]}"
        return "open", f"round {final} is done, and its net value is owed"
    if passed:
        return "open", f"{lead}, but the {_m.REVIEW_ROLES[1].replace('-', ' ')} in round {bad[0]} is {bad[1]}"
    if reached:
        return "open", f"{lead}, but the review row owes {owed} rounds"
    if not rounds and not owed:
        return "done", "no round owed for a docs-only change"
    return "open", f"round {top} is not passed" if top else "no round is recorded"

def round_three_refusal(a, earlier):
    """-> the reason a new record's last round (REVIEW_LAST_ROUND) is refused, or "" (decision pr-review-record, the done rules: every change is done at
    the first round or fix verifier that passes, so the last round follows only a failed second round). `a` is the parsed command line, `earlier` this
    pull request's parsed earlier records, oldest first. An earlier entry that did not parse is None and is skipped. A record that holds the second
    and the last round is refused when its rounds up to the second already read done. A record that opens at the last round stands on the chain:
    an earlier record must hold a second round, and no record from the newest one holding it onward may read done (a passed fix verifier after a
    failed second round reads done). A failed first round and a failed fix verifier lead to the second round, never to the last: no fix verifier
    stands in for a failed second round. A last round after an earlier last round is refused. Reads no host."""
    earlier = [e for e in earlier if e]
    rounds = [r for r in a.round if r[0] <= 2]
    if not any(r[0] == _m.REVIEW_LAST_ROUND for r in a.round):
        return ""
    def done(rec):
        return review_state(rec, rec["head"])[0] == "done"
    if min(r[0] for r in a.round) < _m.REVIEW_LAST_ROUND:  # the record repeats the earlier rounds before its last one
        shown = {"head": a.head, "kind": a.kind or "normal", "net": a.net_value, "rounds": rounds, "fix": None, "grant": None}
        return "round 3 follows a passed round 2, and a pass ends the review." if rounds and done(shown) else ""
    if any(r[0] >= _m.REVIEW_LAST_ROUND for e in earlier for r in e["rounds"]):
        return "this pull request already holds a round 3. A head that moved after a passed round 3 takes the full form: rounds 1-3 in one record, with no Fix check line."
    two = [i for i, e in enumerate(earlier) if any(r[0] == 2 for r in e["rounds"])]
    if not two:
        return "a record that opens at round 3 needs a failed round 2 on this pull request before it: a failed round 1 and a failed fix verifier lead to round 2."
    if any(done(e) for e in earlier[two[-1]:]):
        return "round 3 follows a failed round 2, and a passed round or fix verifier after it ends the review."
    return ""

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

def edits_outside_conflict(root, parents, tree):
    """-> the paths where `tree` differs from git's own merge of `parents` (merge_tree) and that git did not report as conflicted: the edits a hand
    resolution of a conflicted merge makes beyond its conflict. A conflicted path may hold any resolution. A merge git can run clean, or a diff that
    cannot run, raises Stop: unknown, never an empty list. Cost: one merge_tree and one `git diff-tree` start."""
    state, merged, files = _m.merge_tree(root, *parents)
    if state != "conflict":
        raise _m.Stop(f"git's merge of {', '.join(p[:9] for p in parents)} is not conflicted, so no conflict bounds its edits " + _m.REVIEW_CITE)
    c, out = _m.sh(["git", "-C", root, "diff-tree", "-r", "--name-only", "-z", merged, tree])
    if c:
        raise _m.Stop(f"git diff-tree exited {c}: {' '.join(out.split())[:200]} " + _m.REVIEW_CITE)
    return sorted(set(f for f in out.split("\0") if f) - set(files))

def clean_merges_after(h, head, live, base=None, claims=None, root=None, merges_only=False):
    """True when every commit after `head`, up to the live head `live`, is a clean merge of main. A clean merge of main has two
    parents, a second parent main holds (Host.holds_head_gh, main being `base`, else the host's base), and git's clean merge of its parents as its tree
    (merge_state). `claims`, the stamp config path: a one-parent claim commit also counts (claim_only, read in the host's checkout). A one-parent records-page
    commit (page_only) counts on the walk, with or without `claims`, but only when the committed page is what the generator writes for its tree
    (page_is_generated): the tool's own rebuild, never a hand edit. `root` is the checkout every git read runs in, else the host's (h.cwd).
    `merges_only` (the lane lint's carry, lint_carried) drops both one-parent routes: any commit with one parent, a claim or a page commit too, ends the walk False (lint_carrying_head walks only to the newest merge and judges what is above it with claim_only). The walk reads the page commit itself, ahead of the claims route, because it must Stop on a
    read it cannot make and must run with no stamp config; claim_only proves a page the same way for its other callers. Both count since the
    merge tool's own claim and its page rebuild move the reviewed head by exactly that. The walk follows first parents from `live` and must reach `head` within
    REVIEW_MERGE_WALK commits. A commit with one parent (an empty commit too), a merge of three, a merge of a branch main lacks, an edited or conflicted merge, a
    longer walk and a head that is never reached are all False. A failed read, a commit read that names no tree, and a merge git cannot read
    (merge_state "unknown") raise Stop: so do a page commit whose reads fail and a generator run that fails: unknown, never False and never True.
    Cost: one commit read per commit walked (each sha read once); one holds_head_gh compare (one gh call) and one merge_state per merge commit (four rev-parse starts and one
    merge-tree start); and at most one fetch_branch_heads a run (merge_state's, for a commit the checkout lacks), with or without `merges_only`. Without
    `merges_only`, also per one-parent commit, page_only's git reads (one per commit, two only for a commit with the subject PAGE_SUBJECT), and for a page commit
    one `git diff-tree`, one temporary worktree, one `git show` and one generator run (at most one per commit within this walk, never repeated for a sha here; measured median 0.56 s, n=5, on a real tool records-page commit).
    A page commit that touches the catalog runs the plain generator, and one that touches a concept page the concept probe; the time of each proof is unmeasured (about 15 s, about 14 s and about 29 s for both
    are one page-write timing each, the PC, Dec 3, 2026, not proof times). No cache spans walks: a relayed-yes confirm on the default base with a proof needed proves the same top catalog or concept commit at least four times
    (the relayed-head check in `main`, `relayed_head_holds` in `confirm`, head_under_claims, proven_head), and three under `merge.requiredChecks` "none" or on a non-default base; this walk adds one more when it carries a review record
    or a lint. The total is unmeasured."""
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
        elif len(parents) == 1 and _m.page_only(root, sha, strict=True):
            if _m.page_is_generated(root, sha):
                sha = parents[0]
                continue
            return False  # a page the generator did not write: a hand edit, which claim_only would not carry either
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
    (REVIEW_LAST_ROUND, or one past it with a grant): then no round is left and the remedy is the ruling of decision hold-unsafe-after-round-3 alone: land what works, and put what still fails in a
    new pull request with its own three rounds, named in the report. Otherwise a new branch with a new PR is the last resort. A tree read that
    cannot run offers neither, and says so. Cost: two commit reads (same_tree) when a record exists."""
    steps, unknown = [], ""
    try:
        match = None if last is None else same_tree(h, last["head"], head)
    except (_m.Stop, _m.subprocess.TimeoutExpired, OSError) as e:
        match, unknown = None, f"Whether this head holds the tree the earlier record reviewed is unknown ({' '.join(str(e).split())[:300]}), so no tree-based remedy is offered. "
    if match:
        steps.append(f"First, carry by tree: this head holds the tree the earlier record reviewed, so open a new PR for it whose body has the line `Replaces #{n}`; the record and the lane lint carry to it.")
    elif match is False and last["rounds"] and min(r[0] for r in last["rounds"]) >= _m.REVIEW_LAST_ROUND and not (last["fix"] and last["fix"][3] != "PASS"):  # a fix form that reposts the last round alone is refused (round_three_refusal)
        top = max(r[0] for r in last["rounds"])
        if any(v != "PASS" for i, _, _, v in last["rounds"] if i == top):
            return unknown + (f"Round {top} failed, so no round is left: land what works, put what still fails in a new pull request with its own three rounds, "
                              "which starts at round 1, and name that pull request in the report.")
        steps.append(f"First, the full form: after a fresh review of the whole diff, post rounds 1-{top} in one record with no Fix check line" + (" and the Grant line." if top > _m.REVIEW_LAST_ROUND else "."))
    elif match is False and not (last["fix"] and last["fix"][3] != "PASS"):
        steps.append(f"First, a fix verifier on the delta: post the earlier rounds again, with --fix-check {last['head']}:reviewer:{review_round_model(_m.REVIEW_FIX_ROW)}:PASS, after a reviewer has read only the diff since that head.")
    elif match is False:  # the earlier fix verifier failed: the next round follows it, never a new lane first
        row_last = review_policy()[1]
        nxt = _m.review_next_round(last, earlier, row_last)
        if nxt is None:
            return unknown + (f"The fix verifier failed after round {row_last + bool(last.get('grant'))}, the last round, so no round is left: land what works, put what still fails in a new pull request "
                              "with its own three rounds, which starts at round 1, and name that pull request in the report.")
        steps.append(f"First, the next round: after a fresh reviewer reads the whole diff of this head as round {nxt}, post the earlier rounds again with that round's line and no --fix-check.")
    return unknown + " ".join(steps + ["A new branch with a new PR is the last resort."])

def ruling_cite_unproven(cwd, n, rid):
    """-> "" when `rid`, a ruling cited by pull request `n` (a grant), holds, else one line on why it does not. The
    id must be `own-<N>-<letters>` with N the pull request's own number, so a ruling of another pull request or a bare slug lifts nothing. The
    ruling is an entry of the one store reader (ruled_store) on origin's record branch of the checkout that holds `cwd`: its own id is the cited id, its status is open,
    check_entry flags nothing and it is not unchecked. Cost: the reader's two git starts (ls-tree, cat-file --batch), no fetch: it reads the copy
    this checkout last fetched."""
    if not _m.re.fullmatch(rf"own-{n}-[a-z]+", rid):
        return f"ruling {rid} is not named own-{n}-<letters>, for this pull request"
    import local_time  # hooks/local_time.py repo_root, a walk up to the checkout's root that starts no process
    root = local_time.repo_root(cwd or ".") or cwd or "."  # the record branch key is read at the root
    ref, why = _m.ruled_store.store_ref(root)
    if why:
        return f"the ruling store cannot be read in this checkout, so ruling {rid} is unproven ({why})"
    entries, state = _m.ruled_store.read_store(root, ref)
    if state != "ok":
        return f"the ruling store at {ref} is {state} in this checkout (fetch origin {ref.partition('/')[2]}, then run again)"
    entry = next((e for e in entries if e.get("id") == rid), None)
    if entry is None:
        return f"{ref} holds no ruling whose own id is {rid}"
    if entry.get("status") != "open" or _m.ruled_store.check_entry(entry) or _m.ruled_store.is_unchecked(entry):
        return f"ruling {rid} is not an open, checked entry of the store"
    return ""

REVIEW_SURVIVAL_UNKNOWN = "whether only clean merges of main follow the reviewed head is unknown"  # the why of a stale record whose clean-merge read could not run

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

def lint_carrying_head(root, cfgrel, base, n, passed, live, h=None, source_passed=()):
    """-> the first head of `passed` (else of `source_passed`) whose lane-lint PASS holds for the live head `live` of pull request `n`, None when none does; lint_carried is its yes or no, and a reviewed draft's row
    names the head (reviewed_read). Three forms carry it, and the second may be followed by the first. Claim chain: every commit after the
    PASS is a claim or a records-page commit the generator proves (claim_only, against `base`). Clean merge of main (a lane-lint PASS carries across one, since a clean merge adds no lane change to lint):
    every commit after the PASS, up to `live`, is a clean merge of main, read by clean_merges_after with `merges_only`, through `h`: two parents, the second on main, and git's
    own merge of the parents as the tree. A claim chain may follow those merges (ruling own-868-a-lift-carry-limit), proved against `base` as the direct form is: the newest first-parent merge
    splits the range, the walk judges up to it and claim_only judges above it. A claim or a page commit before a merge (merge, claim, merge too), a merge with any other change, a conflict-resolved merge, a tree that differs from git's own
    merge and a merge git cannot read are not carried. Main is the repo's default branch (default_branch), never `base`, the pull request's own base: a merge of a stacked pull
    request's base is no merge of main. This form needs no stamp kinds, and without `h` it does not read. Equal tree: a PASS on a head of `source_passed` (the passes of the source a
    replacement names, replaces_source) holds when its tree equals the tree of `live` (same_tree, through `h`; step review-carries-by-tree). The lane lint carries no other form.
    The checkout `root` fetches the pull request's head first when it lacks `live`. A read that fails is False, a generator that cannot prove a page commit too: the carry reads
    absent, so the lint reads not carried, never passed. The one home of that carry, for the join (lint_check), `--reviewed` and `--release-check`.
    Cost: one `git rev-list` for each head of `passed`. With no merge after it, the claim chain's git reads (claim_only) and then the walk's reads. With a merge after it, the walk's
    reads up to the newest merge (see clean_merges_after's Cost), and claim_only's reads, generator runs for page commits among them, when commits follow that merge.
    At most one default_branch read a call, and none when the first head carries by a claim chain with no merge, without `h`, or with `passed` empty: a failed read is kept
    and read as no carry for each later head."""
    if passed:
        if _m.git(root, "cat-file", "-e", f"{live}^{{commit}}")[0]:
            _m.git(root, "fetch", "-q", "origin", f"+refs/pull/{n}/head:refs/remotes/origin/pull/{n}")
        main, main_failed = None, False
        for x in passed:
            top = ""  # the newest first-parent merge after x: "" when there is none, or the read fails
            try:
                c, out = _m.git(root, "rev-list", "--first-parent", "--merges", "--max-count=1", f"{x}..{live}")
                top = "" if c else out.strip()
            except (_m.subprocess.TimeoutExpired, OSError):
                pass
            if not top:  # a range with a merge is never a claim chain, so only this case asks
                try:
                    if _m.claim_only(root, cfgrel, base, x, live):
                        return x
                except (_m.Stop, _m.subprocess.TimeoutExpired, OSError):  # claim_only raises Stop when the generator cannot prove a page commit: no carry by this form, and the walk below still reads
                    pass
            if h is None or main_failed:
                continue
            try:
                main = main or _m.default_branch(root)
            except (_m.Stop, _m.subprocess.TimeoutExpired, OSError):  # main unread: no merge of main can be proved
                main_failed = True
                continue
            try:
                end = top or live  # up to `end` only clean merges of main count, above it only a claim chain
                if clean_merges_after(h, x, end, main, root=root, merges_only=True) and (end == live or _m.claim_only(root, cfgrel, base, end, live)):
                    return x
            except (_m.Stop, _m.subprocess.TimeoutExpired, OSError):  # a read that cannot run proves no carry
                pass
    for x in source_passed if h is not None else ():
        try:
            if same_tree(h, x, live):
                return x
        except (_m.Stop, _m.subprocess.TimeoutExpired, OSError):
            return None
    return None

def source_lint_passed(h, n, body):
    """-> (source, passed): the source number that the body of pull request `n` names (replaces_source) and the heads that carry a lane-lint PASS on
    it, newest first; (None, []) when it names none. A source read that cannot run gives no heads, which reads as no carry (lint_carried is False).
    Cost: Host.source_comments, once per source a run."""
    m = replaces_source(n, body)
    if m is None:
        return None, []
    try:
        return m, lint_passed(h.source_comments(m)[1].get(m, []))
    except (_m.Stop, _m.subprocess.TimeoutExpired, OSError):
        return m, []

def lint_check(h, n, info, root, cfgrel):
    """A join needs a lane-lint PASS at the live head unless CI proved the head (decision lanes-run-no-full-ci-job): read from the repo's comment list, the one read the
    review record uses. No PASS that names the live head, a FAIL, an unreadable result, or a failed read is a Stop that names `merge --lane-lint <n>`; a failed read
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
    lint = lint_verdict(h, n, info, root, cfgrel)
    if lint != "pass":
        raise _m.Stop(f"#{n} at {info['head'][:9]} is not ready to join: {LINT_NOT_READY[lint][1]}. Run `merge --lane-lint {n}`, then join again. {_m.LANE_LINT_CITE}")

def lint_verdict(h, n, info, root, cfgrel):
    """-> "pass", "fail", "unknown" or "none": the lane lint of the live head info["head"], read from the repo's comment list. "pass" also when a PASS for an earlier
    head is carried to it (lint_carried). The one home of that read, for the join (lint_check) and the pending-run lift (lint_proves_head). It does not read the rollup.
    A failed comment read is a Stop that names `merge --lane-lint <n>`: `lane lint unknown`, never a pass."""
    try:
        lints = h.issue_comments(info.get("created") or "1970-01-01T00:00:00Z")[1]
    except _m.Stop as e:
        raise _m.Stop(f"lane lint unknown for #{n}: the comments could not be read ({' '.join(str(e).split())}). Run `merge --lane-lint {n}` when GitHub answers, then join again. {_m.LANE_LINT_CITE}")
    lint = lint_state(lints.get(n, []), info["head"])
    if lint == "none":
        older = lint_passed(lints.get(n, []))
        if older and not _m.git(root, "fetch", "-q", "origin", f"+refs/heads/{info['branch']}:refs/remotes/origin/{info['branch']}")[0]:
            if lint_carried(root, cfgrel, info["base"], n, older, info["head"], h):
                return "pass"
        if lint_carried(root, cfgrel, info["base"], n, [], info["head"], h, source_lint_passed(h, n, info.get("body"))[1]):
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
