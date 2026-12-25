"""The main-run family of the merge tool (decision merge-split-by-family): the verdict on main's runs, the red-main check and the revert proof that read it, and merge.ignoreChecks.

merge/merge.py loads this file at its end, by path, as a new module for each copy of merge.py (`load_family`), so two copies of merge.py hold two copies of this code. It keeps each name here: `name = _mr.name`.
Each name that merge.py binds is read here as `_m.<name>` when the code runs: `_m` is a view of that copy's own globals, set before this file runs. A patch of merge.<name> then reaches this code, and no copy reads another's names.
A name defined here is called here by its own name, so a patch of it for this code is on merge._mr.<name>. merge.py's own callers read the rebound merge.<name>.
This file never imports merge: under the guard the merge module is named merge_tool, so that import would load a second copy.
"""
_m = globals()["_m"]  # set by merge.py's load_family before this file runs; read as a global so that a static check sees it bound

RED_CITE = "(rule git-red-main-reverts, a red main: its revert or fix is the top lane, and a PR may merge onto it)"
RED_TESTS_SHOWN = 12  # the failing tests the merge line on a red main names before it says "and N more"
CANCELLED_NO_RED = "was cancelled with no red job"  # base_state words an unknown cancelled run with it; red_base reads it back to give the cancelled run its own headline
RERUN_REMEDY = "gh run rerun"  # base_state names it for a cancelled run on the base's head; red_base reads it back to name the remedy in its way out
RERUN_FAILED_ONLY = "--failed"  # the flag after `{RERUN_REMEDY} <id>` that re-runs a run's failed and cancelled jobs and keeps its passed ones (owner, 16:11 CST Dec 1, 2026, ruling 27c, beside Sim Manager's 15:21 CST Nov 25, 2026 lean "lean --failed", which the owner took as his yes at 16:11): a cancelled run gets it only beside a red run in the same verdict, a first red run always; the one home of the form
RERUN_IN_FLIGHT = "is a re-run still going"  # base_state words an unknown re-run with it; red_base reads it back to give the re-run its own headline
BREAKING_MERGE = "breaking merge:"  # base_state words the first red run with a green parent, once its re-run is red again, with it
MAIN_RUNS_READ = 100  # the runs of one event one read of the base holds: base_runs reads one page for each event of events.json, never every page, so runs of an event no judge reads (a Pages build, `dynamic`) take no place. A full page of a non-schedule event also drops the older runs of the other non-schedule events, but not one that may clear a scheduled run (clear_rule.within_full_lists). 100 is the most a page gives, and what the CI alarm reads per event. The pages workflow runs on push, so it still takes a place on the push page: at three runs a push, 100 hold 33 pushes
MAIN_RUN_BASE = "main"  # the branch `merge --main-run` judges
RUN_OUTCOMES = RUN_GREEN, RUN_NO_VERDICT, RUN_CARRIED, RUN_FIRST_RED, RUN_NEW_BREAK, RUN_UNKNOWN, RUN_CLEARED, RUN_DID_NOT_CLEAR, RUN_SUPERSEDED = (
    "green", "no verdict", "carried", "first red", "new break", "unknown", "cleared", "did not clear", "superseded")  # the outcome words of a main run's verdict line; one spelling each
CLEAR_RULE_NO_EVIDENCE = "workflow_dispatch"  # an event that carries no push-skip evidence: clear_rule.empty_without_evidence then asks only whether a suite ran

def replaced_note(replaced):
    """-> the words that name each run a breaking merge's span holds that was replaced (clear_rule.replaced_in_span), or "". base_state and main_run_verdict print the one text."""
    return "".join(f"; run {r['id']} at {str(r.get('head_sha'))[:9]} was replaced inside that span, so its commit may be the cause too" for r in replaced)

def load_clear_rule():
    """The module of actions/ci-alarm/clear_rule.py, beside events.json: the one home of the failed-run clear, the empty-run rule and the judgment of main's runs (`judge`, `red_jobs`), which the CI alarm calls too. Loaded when asked, not at the top, as the records generator is not: a copy of this file alone still loads."""
    if _m.os.path.dirname(_m.ALARM_EVENTS) not in _m.sys.path:
        _m.sys.path.insert(0, _m.os.path.dirname(_m.ALARM_EVENTS))
    import clear_rule
    return clear_rule

REVERT_OF_LINE = _m.re.compile(r"(?m)^" + _m.REVERT_OF_TEXT + r"(?![0-9a-f])")  # revert_proven and main_run_verdict: the line alone, so a revert line quoted mid-line never proves a revert

def ignore_checks(cfg):
    """merge.ignoreChecks -> {name: reason}. An entry without a name or a non-empty reason refuses the config."""
    out = {}
    for e in cfg.get("merge", {}).get("ignoreChecks", []):
        if not isinstance(e, dict) or not all(isinstance(e.get(k), str) and e[k].strip() for k in ("name", "reason")):
            raise _m.Stop(f"merge.ignoreChecks entry {e!r} needs a name and a non-empty reason. Config refused.")
        out[e["name"]] = e["reason"]
    return out

def pull_number_in_title(line):
    """-> the pull request number in a commit's first line, as a string, or None: `Merge pull request #N` for a merge commit, `(#N)` last for a squash."""
    m = _m.re.match(r"Merge pull request #(\d+)\b", line) or _m.re.search(r"\(#(\d+)\)\s*$", line)
    return m.group(1) if m else None

REVERT_WALK_MAX = 200  # commits revert_proven reads from the breaking merge up to the base's head; a longer walk is not proven

def _shas(read):
    """A git list read (rc, out) -> its 40-hex shas in order, or None when it holds more than REVERT_WALK_MAX (a true no). Raises Stop when the read failed or any line is not a sha: revert_proven reads that as a proof it could not read."""
    c, out = read
    lines = out.split()
    if c or not all(_m.re.fullmatch(r"[0-9a-f]{40}", x) for x in lines):
        raise _m.Stop("a list read of the revert's proof failed, so the proof is unread (decision no-merge-onto-red-main)")
    return None if len(lines) > REVERT_WALK_MAX else lines

UNREAD = "unread"  # revert_proven(beside_ok=True) answer for a proof it could not read

def revert_proven(root, host, base, beside_ok=False):
    """True when a red base is lifted by a revert already merged with its tree proven (ruling own-823-b-revert-merge-lifts-red, decision no-merge-onto-red-main).
    Merges resume when the revert merges, with its run still going (ruling own-745-b-resume-at-revert), and stay resumed while unrelated commits land above it.
    Read from the facts base_state left on the host (`base_facts`), never from its prose. All must hold:
    - exactly one red run, no cancelled run, no re-run in flight and no other red read beside it, and exactly one blamed sha B (the breaking merge, with no replaced run in its span), named by its full sha;
    - origin/<base> is the head the runs were read at, and B is its ancestor;
    - of every commit from B up to the head (any parent, so a revert under a catch-up merge counts; at most REVERT_WALK_MAX), exactly one, R, says `This reverts commit <B>`;
    - no commit there names R, or the commit that landed R, as reverted (a re-land);
    - the landing commit is the oldest commit of the head's first-parent line that holds R. Its title names pull request N (`Merge pull request #N`, or `(#N)` for a squash);
    - the landing commit's tree is the tree of N's head, and that head's checks read green (Host.head_state, the one reader);
    - the red run sits on B or between B and the landing commit, never on the landing commit or above it (the revert's own run, or a later merge, failed).
    A first red names no breaking merge, so it never lifts. Any read that fails, or a walk past the cap, is not proven: unknown never reads clear.
    Skipped runs are no evidence here. Cost accepted by the owner: a revert that does not fix the failure reads clear until the next full run.
    `beside_ok` leaves out the first condition's cancelled run and re-run in flight: red_base asks it, to learn whether the revert would have lifted the red but for a run that reads unknown.
    With `beside_ok`, a proof that could not be read (any git read of it fails, the pull request or tree read fails, or the revert's checks read unknown) returns UNREAD, which is truthy: red_beside then
    reads the base unknown, as decision no-merge-onto-red-main R4 says a failed read is. Without it, such a read is just not proven. A walk past the cap and a merge-base that says not an ancestor (rc 1) are true noes, not failed reads."""
    facts = getattr(host, "base_facts", None)
    if not facts or len(facts["blamed"]) != 1 or facts["red"] != 1 or (facts["others"] and not beside_ok):
        return False
    unread = UNREAD if beside_ok else False
    sha = facts["blamed"][0]
    try:
        c, head = _m.git(root, "rev-parse", f"origin/{base}")
        if c:
            return unread
        if head != facts["head"]:
            return False
        c, _ = _m.git(root, "merge-base", "--is-ancestor", sha, head)
        if c not in (0, 1):
            return unread  # rc 1 is "not an ancestor", a true no; any other code is a read that failed
        if c:
            return False
        c, out = _m.git(root, "log", "-z", "--format=%H%n%B", f"-n{REVERT_WALK_MAX + 1}", f"{sha}..{head}")
        said = [e.strip("\n").partition("\n") for e in out.split("\0") if e.strip()]
        if c or not all(_m.re.fullmatch(r"[0-9a-f]{40}", x) for x, _, _ in said):
            return unread
        if len(said) > REVERT_WALK_MAX:
            return False

        def reverting(s):  # the commits whose message says `This reverts commit <s>`; a longer hex (another sha that starts with s) is no match
            return [x for x, _, text in said if s in REVERT_OF_LINE.findall(text)]
        reverts = reverting(sha)
        if len(reverts) != 1:
            return False
        revert = reverts[0]
        chain = _shas(_m.git(root, "rev-list", "--first-parent", f"-n{REVERT_WALK_MAX + 1}", f"{sha}..{head}"))
        holds = _shas(_m.git(root, "rev-list", "--ancestry-path", f"-n{REVERT_WALK_MAX + 1}", f"{revert}..{head}"))
        if chain is None or holds is None:
            return False  # a walk past the cap
        landed = next((x for x in reversed(chain) if x == revert or x in holds), None)  # chain is newest first
        if landed is None or reverting(revert) or reverting(landed):
            return False
        above = _shas(_m.git(root, "rev-list", "--ancestry-path", f"-n{REVERT_WALK_MAX + 1}", f"{landed}..{head}"))
        if above is None:
            return False  # a walk past the cap
        below = ({sha} | {x for x, _, _ in said}) - set(above) - {landed}
        if not all(r in below for r in facts["red_heads"]):
            return False
        title = _m.git(root, "log", "-1", "--format=%s", landed)
        if title[0]:
            return unread
        n = pull_number_in_title(title[1])
        if not n:
            return False
        kept = {k: getattr(host, k) for k in ("base", "branch") if hasattr(host, k)}
        try:
            info = host.pr(int(n))  # a read that also sets host.base and host.branch to that pull request's: put them back
        finally:
            for k, v in kept.items():
                setattr(host, k, v)
        trees = [_m.git(root, "rev-parse", f"{x}^{{tree}}") for x in (landed, info["head"])]
        if any(c for c, _ in trees):
            return unread
        if trees[0][1] != trees[1][1]:
            return False
        state = host.head_state(int(n), sha=info["head"])
        return unread if state.startswith("unknown") else _m.head_not_green(state) is None
    except (_m.Stop, _m.subprocess.TimeoutExpired, OSError, KeyError, ValueError, IndexError, TypeError):
        return unread

def base_verdict(root, host, base):
    """host.base_state over the workflow files on origin/<base>, with a red lifted to green when revert_proven says the revert of the breaking merge landed on the base with its
    tree proven and no red run on it or above it. The one place both the preview and red_base read, so they print one verdict. A failed read of the workflow files is unknown."""
    try:
        flows = _m.base_workflows(root, f"origin/{base}")
    except (_m.Stop, _m.subprocess.TimeoutExpired, OSError) as e:
        return "unknown", " ".join(str(e).split())
    verdict, detail = host.base_state(base, flows)
    if verdict == "red" and revert_proven(root, host, base):
        return "green", ""
    return verdict, detail

def failing_names(lines):
    """-> the test names of the failing log `lines` (Host.failed_lines), each `file::case` as failing_line parses it, in log order, once each. The one home of how a red run's test is named: red_line and main_run_verdict print the same name."""
    names = []
    for text in lines:
        parsed = _m.failing_line(text)
        name = "::".join(x for x in (parsed or (None, None)) if x)
        if name and name not in names:
            names.append(name)
    return names

def red_line(host):
    """The text of the one line a merge or a preview prints for a red base (ruling Q5 v, owner, chat, 10:42 CST Nov 20, 2026): each red check of the base's red runs, and the failing tests the red
    jobs' logs name, read through Host.failed_lines. A new break then shows as a new name. A log that cannot be read in full says so, and the tests that were read still print.
    Cost: one jobs read and one log read per failed job, per red run, on a red base only; nothing on a green one."""
    facts = getattr(host, "base_facts", None) or {}
    ids, jobs = facts.get("red_ids") or [], facts.get("red_jobs") or []
    checks = sorted({name for names in jobs for name in names})
    tests, why = [], ""
    for run_id in ids:
        try:
            lines = host.failed_lines(run_id)
        except _m.UnreadJobs as e:
            lines, why = e.lines, "; some failing tests could not be read"
        except (_m.Stop, _m.subprocess.TimeoutExpired, OSError, KeyError, ValueError, TypeError):
            lines, why = [], "; the failing tests could not be read"
        tests += [name for name in failing_names(lines) if name not in tests]
    shown = ", ".join(tests[:RED_TESTS_SHOWN]) + (f" and {len(tests) - RED_TESTS_SHOWN} more" if len(tests) > RED_TESTS_SHOWN else "")  # cut-ok: the line ends with "and N more" for the tests it leaves out; hooks/cut_list.py would change the printed text (debt cut-lists-lack-totals)
    return (f"Red checks: {', '.join(checks) or 'none named (the run ended red with no red job)'} (run {', '.join(str(i) for i in ids)}). "
            f"Failing tests: {shown or 'none named'}{why}")

def base_runs(host, base):
    """-> (code, runs), as host.api answers: the runs of `base` of the judged events (`host.BASE_EVENTS`, the keys of events.json), newest first: one page of MAIN_RUNS_READ for each event, asked of GitHub by `event=`, less the runs a full page cuts (clear_rule.within_full_lists). base_state and main_run_verdict read the base here. A failed read of any one event gives that read's code and words in place of the runs, so the verdict is unknown and never green."""
    pages = []
    for event in host.BASE_EVENTS:
        c, out = host.api("actions/runs", fields={"branch": base, "event": event, "per_page": MAIN_RUNS_READ})
        if c:
            return c, out
        pages.append(_m.json.loads(out)["workflow_runs"])
    rows = {}  # by id, so a run is judged once and never stands as its own run before
    for r in _m.heapq.merge(*pages, key=lambda r: r["id"], reverse=True):  # each page keeps GitHub's newest-first order; GitHub gives run ids in creation order
        rows.setdefault(r["id"], r)
    return 0, load_clear_rule().within_full_lists(list(rows.values()), lambda r: r["id"], lambda r: r["path"].split("@")[0], MAIN_RUNS_READ)

def covering_run(host, sha, runs):
    """-> (run, why): the push run of `runs` (newest first) that covers `sha`, a commit with no push run of its own there: the merge queue can push several merges at once, and one run, on the last of them, stands for all. It is the oldest push run whose head holds `sha`. (None, "") when no push run holds it.
    (None, why) when the answer cannot be read: a failed compare, a list GitHub cut (250 commits), a head that does not contain `sha`'s history, or no push run of that workflow from before `sha` (its own run may have left the page).
    Cost: one compare read, of `sha` to the newest push run's head."""
    pushes = [r for r in runs if r["event"] == "push"]
    if not pushes:
        return None, ""
    c, out = host.api(f"compare/{sha}...{pushes[0]['head_sha']}")
    if c:
        return None, f"the compare read that finds the run that covers it failed: {out}"
    read = _m.json.loads(out)
    if read["status"] == "diverged":
        return None, f"the head of run {pushes[0]['id']} and that commit have diverged, so no run can be said to cover it"
    if read["status"] != "ahead":
        return None, ""  # behind: the newest push run is older than the commit
    if read["total_commits"] > len(read["commits"]):
        return None, f"GitHub cut the list of the {read['total_commits']} commits after it to {len(read['commits'])}, so the run that covers it cannot be told"
    after = {x["sha"] for x in read["commits"]}
    oldest = next((r for r in reversed(pushes) if r["head_sha"] in after), None)
    if oldest is None:
        return None, ""
    cover = next(r for r in pushes if r["head_sha"] == oldest["head_sha"] and r["path"] == oldest["path"])
    if not any(r["path"] == cover["path"] and r["head_sha"] not in after for r in pushes):
        return None, "no push run from before that commit is among the runs read, so its own run may have left the list"
    return cover, ""

def main_run_verdict(host, sha, base=MAIN_RUN_BASE, run_id=None, shared=False):
    """-> (outcome, line): the verdict on the push run of commit `sha` on `base`, judged against the push run before it. `line` is `main run <sha9>: <outcome>. <detail>`, and `outcome` is one of RUN_OUTCOMES.
    It reads and writes nothing else: no merge, no re-run, no API write. The one home of that verdict (decision no-merge-onto-red-main, the red-main check); no git read. Host.api reads the repo from the working directory, so run it inside the repo's checkout: elsewhere every read fails and the verdict is unknown.
    - green: the run ran a suite and every red job of the run before passed or never was red.
    - no verdict: a run that ran no suite (push-skip or scope skipped every check) says nothing about the base, so it is neither green nor carried. This reads emptiness alone, with no push-skip evidence (ruling own-812-a-judge-suite-runs; clear_rule.empty_without_evidence with an event that carries none).
    - carried: red with no red job and no failing test the run before did not have; or a run that skipped a job red before, which the line marks `not re-run`.
    - first red: a new red job or test on a first attempt, or a red job that names no test (a step timeout). The line names `gh run rerun <id> --failed`; nothing is blamed.
    - new break: a new name red again on the re-run (`blames`, the one home of when a merge is blamed). The line names this run's commit, never an earlier one.
    - cleared or did not clear: the run is a revert (a line of its commit message says `This reverts commit`, REVERT_OF_LINE) of a red base, and it is green with every red job re-run, or it is not.
    - covered: a commit with no push run of its own is judged by the run that covers it (covering_run), with the covering run's own verdict. A green, no verdict or superseded covering run reads superseded, exit 0.
      Any other verdict is the line's outcome, and the line says that the run covers several merges. Its new break names no commit and no pull request as the breaker (`shared`, set for that run's verdict).
    - superseded: a cancelled push run with no job started that a newer run of its group replaced (clear_rule.superseded_run, the one home of that test), and the newest run of the group, which covers it, is green or ran no suite. Exit 0.
      Its commit has no verdict of its own; the covering run decides. Any other verdict of the covering run (unknown, first red, carried, new break, cleared, did not clear) is the line's outcome, with the covering run's own words, and exits as that outcome does.
      A new break names each run replaced inside its span (replaced_note). `run_id` picks the run by id, for the covering run's own verdict; with it, `sha` is that run's head.
    - unknown: a failed read, the run or the run before still going, a cancelled run that is not superseded, no run of `sha` on the page and none that covers it, a covering run that cannot be told, or no earlier run to tell new from carried. Unknown never reads green, first red or carried.
    Job rules: Host.red_jobs (what makes a job red) and clear_rule (what a suite is). Failing names: Host.failed_lines and failing_names, as red_line prints them.
    Cost: one runs read (one page) for each event of events.json (base_runs) and one jobs read for the run (a cancelled run with a newer run of its group costs that one read to tell it superseded, then the covering run's verdict: the runs reads again and its own reads); on a red run one log read per failed job.
    A new break also reads the jobs of each cancelled run it stepped over that a newer run is above. The run before costs one jobs read, and a run stepped over (cancelled, or with no suite) one more each; when it was red and the run is not a revert,
    one log read per failed job of it. A commit with no push run of its own costs one compare read and then the covering run's verdict (the runs reads again and its own reads). Nothing else."""
    sha9 = sha[:9]

    def line(outcome, detail):
        return outcome, f"main run {sha9}: {outcome}. {detail}"

    def unknown(why):  # a failed read is a verdict line, never a refusal: no Stop leaves this function
        return line(RUN_UNKNOWN, f"{' '.join(str(why).split()) or type(why).__name__} {_m.UNKNOWN_CITE}")
    try:
        clear_rule = load_clear_rule()
        c, out = base_runs(host, base)
        if c:
            return unknown(out or "Stop")
        runs = [r for r in out if r["event"] in host.BASE_EVENTS and r["name"] not in host.ignore]
        at = next((i for i, r in enumerate(runs) if (r["id"] == run_id if run_id else r["event"] == "push" and str(r.get("head_sha")).startswith(sha))), None)
        if at is None:
            cover, why = (None, "") if run_id else covering_run(host, sha, runs)
            if why:
                return unknown(why)
            if cover is None:
                return line(RUN_UNKNOWN, f"no push run of that commit is among the runs read of {base}")
            got, said = main_run_verdict(host, cover["head_sha"], base, cover["id"], shared=True)
            cover_says = said[len(f"main run {cover['head_sha'][:9]}: {got}. "):]
            told = (f"that commit has no push run of its own, and run {cover['id']} at {cover['head_sha'][:9]} (now {cover['conclusion'] or cover['status']}) "
                    "covers several merges, this one among them")
            if got in (RUN_GREEN, RUN_NO_VERDICT, RUN_SUPERSEDED):
                return line(RUN_SUPERSEDED, f"{told}: {cover_says}")
            return line(got, f"{told}, so a new break may be another pull request's. It reads: {cover_says}")
        now = runs[at]
        sha9 = now["head_sha"][:9]
        attempt = now.get("run_attempt") or 1
        read = {}

        def jobs_of(r):  # a run's jobs, read once per call
            if r["id"] not in read:
                read[r["id"]] = host.pages(f"actions/runs/{r['id']}/jobs", "jobs")
            return read[r["id"]]

        def ran_no_suite(r):
            return clear_rule.empty_without_evidence(jobs_of(r), CLEAR_RULE_NO_EVIDENCE)

        def tests_of(r):  # -> (failing test names of the run's failed jobs, whether some job's log gave none); any other failed read stops the verdict
            try:
                return failing_names(host.failed_lines(r["id"], jobs_of(r))), False
            except _m.UnreadJobs as e:
                return failing_names(e.lines), True
        if now["status"] != "completed":
            return line(RUN_UNKNOWN, f"run {now['id']} (attempt {attempt}) is still {now['status']}, so it has no verdict yet")
        def group(r):
            return (r["path"], host.BASE_EVENTS[r["event"]])
        if now["conclusion"] == "cancelled":
            if clear_rule.superseded_run(now, runs, jobs_of, group):
                # The newest run of the group covers this commit (ruling of 12:38 CST Nov 25 2026): its verdict is the one that decides. A covering run is never itself replaced, so this recurses once.
                cover = max((r for r in runs if r["id"] > now["id"] and group(r) == group(now)), key=lambda r: r["id"])
                got, said = main_run_verdict(host, cover["head_sha"], base, cover["id"], shared)
                cover_says = said[len(f"main run {cover['head_sha'][:9]}: {got}. "):]
                told = f"run {now['id']} was cancelled before any job started, and run {cover['id']} (now {cover['conclusion'] or cover['status']}) replaced it, so this commit has no verdict of its own"
                if got in (RUN_GREEN, RUN_NO_VERDICT):
                    return line(RUN_SUPERSEDED, f"{told}; run {cover['id']} covers it: {cover_says}")
                return line(got, f"{told}; run {cover['id']} covers it, and reads: {cover_says}")
            return line(RUN_UNKNOWN, f"run {now['id']} was cancelled, so it has no verdict")
        jobs = jobs_of(now)
        passed = now["conclusion"] in ("success", "skipped", "neutral")
        if passed and ran_no_suite(now):
            return line(RUN_NO_VERDICT, f"run {now['id']} ran no suite (push-skip or scope skipped every check), so it says nothing about {base}")
        key = (now["path"], host.BASE_EVENTS["push"])
        before_state, before = "none", None  # the newest earlier run of this file and group that is a verdict: green with a suite, or red
        stepped = []  # the cancelled runs between this run and that verdict: its span, when it breaks main
        for r in runs[at + 1:]:
            if (r["path"], host.BASE_EVENTS[r["event"]]) != key:
                continue
            if r["status"] != "completed":
                before_state, before = "unfinished", r
            elif r["conclusion"] in ("cancelled", "skipped", "neutral") or (r["conclusion"] == "success" and ran_no_suite(r)):
                if r["conclusion"] == "cancelled":
                    stepped.append(r)
                continue
            else:
                before_state, before = ("green" if r["conclusion"] == "success" else "red"), r
            break
        if before_state == "unfinished":
            return line(RUN_UNKNOWN, f"the push run before it, run {before['id']}, is still {before['status']}, so a new red cannot be told from a carried one")
        message = (now.get("head_commit") or {}).get("message") or now.get("display_title") or ""
        revert = before_state == "red" and bool(REVERT_OF_LINE.search(message))
        before_names = host.red_jobs(jobs_of(before))[2] if before_state == "red" else []
        skipped = [n for n in before_names if not any(j["name"] == n and j.get("status") == "completed" and j.get("conclusion") not in ("skipped", "cancelled") for j in jobs)]
        not_re_run = f"; not re-run here, although red in run {before['id']}: {', '.join(skipped)}" if skipped else ""
        if passed:
            if revert:
                return line(RUN_DID_NOT_CLEAR, f"the revert's run {now['id']} is green{not_re_run}") if skipped else line(RUN_CLEARED, f"the revert's run {now['id']} is green and re-ran every job that was red in run {before['id']}")
            if skipped:
                return line(RUN_CARRIED, f"run {now['id']} is green{not_re_run}, so its red is still carried")
            return line(RUN_GREEN, f"run {now['id']} ran its suite and passed")
        names = host.red_jobs(jobs)[2]
        tests, unread = tests_of(now)
        why = "; some failing tests could not be read" if unread else ""
        shown = ", ".join(tests[:RED_TESTS_SHOWN]) + (f" and {len(tests) - RED_TESTS_SHOWN} more" if len(tests) > RED_TESTS_SHOWN else "")  # cut-ok: the line ends with "and N more" for the tests it leaves out; hooks/cut_list.py would change the printed text (debt cut-lists-lack-totals)
        if revert:
            return line(RUN_DID_NOT_CLEAR, f"the revert's run {now['id']} is red: checks {', '.join(names) or 'none named'}; failing tests {shown or 'none named'}{why}")
        if before_state == "none":
            return line(RUN_UNKNOWN, f"run {now['id']} is red, and no earlier push run of this workflow is among the runs read of {base}, so a new red cannot be told from a carried one")
        before_tests = tests_of(before)[0] if before_state == "red" else []
        new_names, new_tests = [n for n in names if n not in before_names], [t for t in tests if t not in before_tests]
        if before_state == "red" and not new_names and not new_tests:
            return line(RUN_CARRIED, f"run {now['id']} is red with the checks and tests run {before['id']} already had (checks {', '.join(names) or 'none named'}), so it adds no new red{not_re_run}{why}")
        new_shown = ", ".join(new_tests[:RED_TESTS_SHOWN]) + (f" and {len(new_tests) - RED_TESTS_SHOWN} more" if len(new_tests) > RED_TESTS_SHOWN else "")  # cut-ok: the line ends with "and N more" for the tests it leaves out; hooks/cut_list.py would change the printed text (debt cut-lists-lack-totals)
        fresh = f"new red checks {', '.join(new_names) or 'none named (the run ended red with no red job)'}; new failing tests {new_shown or 'none named'}{why}"
        if not clear_rule.blames(now):
            return line(RUN_FIRST_RED, f"run {now['id']}: {fresh}. Nothing is blamed until it is red again on a re-run: `{RERUN_REMEDY} {now['id']} {RERUN_FAILED_ONLY}` re-runs its failed jobs")
        number = pull_number_in_title(message.splitlines()[0] if message else "")
        replaced = [r for r in stepped if clear_rule.superseded_run(r, runs, jobs_of, group)]
        breaker = ("The break is in one of the merges it covers, so no pull request is named" if shared else
                   f"{BREAKING_MERGE} commit {sha9}, " + (f"pull request #{number}" if number else "no pull request number in its message"))
        return line(RUN_NEW_BREAK, f"run {now['id']}: {fresh}, red again on its re-run (attempt {attempt}). {breaker}" + replaced_note(replaced))
    except (_m.Stop, _m.subprocess.TimeoutExpired, OSError, ValueError, KeyError, TypeError, AttributeError, ImportError) as e:
        return unknown(e)

def main_run_ignored(sha, cwd):
    """-> ({name: reason}, None) of merge.ignoreChecks read from the merge config on origin's MAIN_RUN_BASE, or (None, the unknown line) when it cannot be read: no run can then be left out
    of the verdict, so a run of an ignored workflow (the pages run) could stand in for the checks run. The one read of that list for `merge --main-run` and the merge watch
    (hooks/ci_wake.py), which reads it once and hands it to main_run_judged and to its own wait. Both callers wait, so the read keeps its network retries inside a hook too. Cost: one fetch of the base and one read of the merge config."""
    try:
        with _m.patient_reads(), _m.contextlib.redirect_stdout(_m.io.StringIO()):  # load_config says its defaults; only merge.ignoreChecks is read here
            return ignore_checks(_m.load_config(cwd or ".", MAIN_RUN_BASE, _m.DEFAULT_CONFIG, " " + _m.UNKNOWN_CITE)), None
    except (_m.Stop, _m.subprocess.TimeoutExpired, OSError) as e:
        why = " ".join(str(e).split())
        return None, f"main run {sha[:9]}: {RUN_UNKNOWN}. The merge config could not be read, so no run can be left out of the verdict: {why}" + ("" if _m.UNKNOWN_CITE in why else " " + _m.UNKNOWN_CITE)

def main_run_judged(sha, cwd, host=None, ignore=None):
    """-> (outcome, line) of main_run_verdict for commit `sha` on a Host that carries the repo's merge.ignoreChecks. The one home of that Host for `merge --main-run` and the merge
    watch (hooks/ci_wake.py): a Host built bare ignores no run, so a green run of a workflow that ignoreChecks names (the pages run) would stand in for the checks run.
    `ignore` is the list a caller has read already (main_run_ignored); none reads it here. A merge config that cannot be read gives an unknown line, never a verdict. `host` is a test host
    that brings its own list. Cost: one fetch of the base and one read of the merge config when `ignore` is none, else none."""
    if host is None:
        host = _m.Host(cwd=cwd)
        if ignore is None:
            ignore, line = main_run_ignored(sha, cwd)
            if ignore is None:
                return RUN_UNKNOWN, line
        host.ignore = ignore
    with _m.patient_reads():  # the watch waits, so a network blip or a rate limit is no verdict
        return main_run_verdict(host, sha)

def main_run_covering(sha, cwd, ignore):
    """-> (head sha, why) for the merge watch (hooks/ci_wake.py), whose wait lists one commit's runs: the head of the run that covers `sha` (covering_run), or None when `sha` has its own push run or no run holds it yet. `why` is the cause when a read failed, else "".
    `ignore` is merge.ignoreChecks, as main_run_ignored read it. Cost: one runs read for each event of events.json, and one compare read when `sha` has no push run of its own."""
    try:
        with _m.patient_reads():
            host = _m.Host(cwd=cwd)
            host.ignore = ignore
            c, out = base_runs(host, MAIN_RUN_BASE)
            if c:
                return None, " ".join(str(out).split())
            runs = [r for r in out if r["event"] in host.BASE_EVENTS and r["name"] not in ignore]
            if any(r["event"] == "push" and str(r.get("head_sha")).startswith(sha) for r in runs):
                return None, ""
            cover, why = covering_run(host, sha, runs)
            return (cover["head_sha"] if cover else None), why
    except (_m.Stop, _m.subprocess.TimeoutExpired, OSError, ValueError, KeyError, TypeError, AttributeError, ImportError) as e:
        return None, " ".join(str(e).split()) or type(e).__name__

def red_beside(root, host, base, verdict):
    """True when a red base reads unknown for the merge: a merged revert would lift the red but for a cancelled or running run beside it, and unknown never reads clear.
    The one read red_base (confirm) and the preview share, so they print one verdict. Call it after base_verdict, which leaves the facts it reads on the host."""
    return verdict == "red" and bool((getattr(host, "base_facts", None) or {}).get("others")) and revert_proven(root, host, base, beside_ok=True)

def red_base(root, host, base, red_ok=""):
    """The red-main check (decision no-merge-onto-red-main): a base whose latest completed run is RED no longer refuses a merge (ruling Q5 v); the merge prints red_line, so a new break shows as a new name.
    The base's UNKNOWN read still refuses: unknown never reads clear.
    --base-red-ok "<reason>" is a reason flag, and Claude may type it with a reason: for an unknown read whose cause the reason names (and for a revert PR, which merges with no flag now). A lift is logged and returns its reason, for record_lift.
    Once a revert of the breaking merge is merged with its tree proven, base_verdict reads the base green (revert_proven), so the red line stops, for later merges too, until a run on the
    revert or above it is red; a revert whose tree is not proven leaves the base red until its own run on the base is green."""
    verdict, detail = base_verdict(root, host, base)
    if verdict == "green":
        return
    rerun = verdict == "unknown" and RERUN_IN_FLIGHT in detail
    beside = red_beside(root, host, base, verdict)
    cancelled = (verdict == "unknown" or beside) and not rerun and CANCELLED_NO_RED in detail
    what = (f"{base}'s latest completed run is red: {detail}" if verdict == "red" else f"{base}'s runs are UNKNOWN, a re-run is still running: {detail}" if rerun
            else f"{base}'s runs are UNKNOWN: {detail}" if cancelled
            else f"{base}'s runs are UNKNOWN, the read failed: {detail}")
    if verdict == "red" and not beside:  # a known red needs no lift: a reason flag beside it is echoed and lifts nothing, so no Reason flag line reaches the merge commit
        if red_ok.strip():
            _m.say(f"merge: {what}. {_m.RED_FLAG}, reason: {red_ok.strip()}. A red {base} needs no lift (ruling Q5 v), so none is recorded.")
        beside_red = (getattr(host, "base_facts", None) or {}).get("cancelled") or []  # the cancelled runs beside the red, each with its re-run: the preview prints them in its detail, this line must too
        _m.say(f"merge: {base} is RED. {red_line(host)}. " + (f"Cancelled beside it: {' | '.join(beside_red)}. " if beside_red else "") + f"This merge goes onto the red {base}; a new name in this list is a new break {RED_CITE}")
        return
    if red_ok.strip():
        _m.say(f"merge: {what}. {_m.RED_FLAG}, reason: {red_ok.strip()}")
        return red_ok.strip()
    way = ("Wait for the re-run to finish, then run again. Or, " if rerun else "Re-run the cancelled run named above, then run again. Or, " if cancelled and RERUN_REMEDY in detail else "") \
        + f"if the unknown read has a known cause, run again with the reason flag {_m.RED_FLAG} \"<reason>\"."
    raise _m.Liftable(f"{what}\nNo batch merges onto a red {base} while a run of it reads UNKNOWN, or sits unread beside a red that a merged revert lifts (ruling Q5 v lets a PR merge onto a known red only). {way[0].upper() + way[1:]} {RED_CITE}")
