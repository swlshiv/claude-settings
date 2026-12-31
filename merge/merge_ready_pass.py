"""The ready pass family of the merge tool (decision merge-split-by-family): `merge N --ready`, the ready checks it runs while the pull request waits, the draft run verdict, the clash and debt rows, and the lines they print.

merge/merge.py loads this file at its end, by path, as a new module for each copy of merge.py (`load_family`), so two copies of merge.py hold two copies of this code. It keeps each name here: `name = _rp.name`.
Each name that merge.py binds is read here as `_m.<name>` when the code runs, never bound at the top: `_m` is a view of that copy's own globals, set before this file runs. A patch of merge.<name> then reaches this code, and no copy reads another's names.
A name defined here is called here by its own name, so a test patches it as merge._rp.<name>; the callers in other files (confirm, run_main) read the rebound merge.<name>.
This file never imports merge: under the guard the merge module is named merge_tool, so that import would load a second copy.
"""
_m = globals()["_m"]  # set by merge.py's load_family before this file runs; read as a global so that a static check sees it bound

DRAFT_CITE = "(decision draft-until-reviewed, every pull request opens as a draft and only the one integration PR goes ready)"

PRE_READY_CLASH_SCOPE = "ready"  # which open PRs the pre-ready run's clash counts (coordinator ruling, undoable): "ready" counts a clash only with a PR that is not a draft and reports the shared files of each draft, with no merge-tree; "all" counts every open PR on the base

PRE_READY_REPORT_LINES = 5  # report lines the clash verdict prints under its line; a repo with hundreds of drafts would print one for each

READY_CHECKS_CITE = "(decision lanes-run-no-full-ci-job, the ready checks: a draft goes ready only when the repo's merge.readyChecks pass)"

# The stdout lines of the draft step that a ready run's reader (hooks/guard_merge.py ready_mark_hit) reads from a session transcript to learn which head the run stood
# for. One home: the step says them from these templates and the guard builds its patterns from the same templates (ready_line_pattern).
READY_PASS_FMT = "merge: the ready checks ({checks}) pass on {sha}."

READY_PASS_SKIPPED_FMT = "merge: the ready checks ({checks}) pass on {sha}, {skipped} skipped."  # a pass beside listed action steps this tool cannot run (step_skip); a row the scoped pass skips counts too; the guard reads it as a pass line too

READY_NO_CHECKS_LINE = "merge: this repo declares no ready checks (merge.readyChecks), so the draft step runs none."

READY_HEAD_FMT = "merge: the head of #{n} is {sha} on {branch}."  # read by hooks/stall_watch.py (TOOL_READY_HEAD), which ties a later push to the PR

READY_DRY_FMT = "merge: the dry merge of {head} into {base} is {dry}."  # a pass on {dry} stands for {head}: the dry merge has the head as its first parent

READY_UNCHECKED_FMT = "merge: the draft step ran no checks on #{n} at {sha}. Nothing was pushed."  # a base other than the default with no ready checks: no worktree, so no other line names the head

# No step prints the two records-page forms. They stay as read-side forms: bin/verdict, hooks/guard_merge.py and lint/test_verdict.py read them.
READY_RECORDS_CURRENT_FMT = "merge: the records page on {branch} at {sha} is current. Nothing was pushed."

READY_RECORDS_PUSHED_FMT = "merge: the records page pushed to {branch} at {sha}."

# No step prints READY_MERGED_FMT now. It stays as a read-side form: bin/verdict, hooks/guard_merge.py and lint/test_verdict.py read it.
READY_MERGED_FMT = "merge: {base} is merged into {branch} at {sha}, here only. Nothing is pushed yet."

READY_CLAIM_STOP_FMT = "{sha} on {branch} holds a Record-claim ({claim}), so the draft step adds no page commit on top of it."  # the head of a Record-claim stop; the stop prints it first, after "merge: "

# `checks` and `claim` hold any text on the line, brackets included (a check name such as "CLAUDE.md size (warns, never fails)" has them): the literal that follows the field ends it.
READY_LINE_FIELDS = {"sha": r"[0-9a-f]{7,40}", "head": r"[0-9a-f]{7,40}", "dry": r"[0-9a-f]{7,40}", "n": r"\d+", "checks": r"[^\n]*", "skipped": r"\d+", "base": r"\S+", "branch": r"\S+", "claim": r"[^\n]*"}


def ready_line_pattern(fmt):
    """The compiled pattern of one READY_*_FMT template: each {name} field is a named group, the rest is literal."""
    parts = _m.re.split(r"\{(\w+)\}", fmt)
    return _m.re.compile("".join(_m.re.escape(part) if i % 2 == 0 else f"(?P<{part}>{READY_LINE_FIELDS[part]})" for i, part in enumerate(parts)))

RECORDS_STEP = "Rules and records move together"  # the checks.yml step that uses $/actions/claude-md-cites; it reads the PR body, so a run with no body skips it (bin/cheap-lints)

from workflow_steps import READY_JOB_PREFIX, ready_job_groups  # noqa: E402  the one home of how a readyChecks name is read; merge.py has put lint/ on sys.path

# The detail bin/ci-job prints for a listed (--step) step it cannot run because it is an action (its `uses:` key): bin/ci-job plan() says `an action (uses: X); CI runs it`
# and its --step branch wraps it as `--step named it, but it did not run (<state>): <detail>`. The copy here is of that text; bin/ci-job is a script with no import, so the two files cannot share a constant.
ACTION_NOT_RUN_DETAIL = _m.re.compile(r"--step named it, but it did not run \(not run locally\): (an action \(uses: .+\); CI runs it)")

# The detail bin/ci-job's if_held prints for a listed step that `--step --scoped` skips because .github/scripts/ci-scope.sh reads its flag false for the diff, wrapped by the same --step line.
# The copy is of that text (same reason as above); only these exact words read as the scope skip.
SCOPE_SKIP_DETAIL = _m.re.compile(r"--step named it, but it did not run \(skipped\): (CI's scope job skips it for this diff \(\.github/scripts/ci-scope\.sh\))")

# The ready pass's two phases (decision lanes-run-no-full-ci-job): bin/ci-job decides which named step is a suite, so the first run of each job passes it `--cheap-first --hold-suites`.
# It runs the job's no-suite steps, then prints `held NAME: <READY_HELD_DETAIL>` for each suite step, or `not run NAME: <READY_CHEAPER_FAILED_DETAIL>` once a no-suite step did not pass.
# The two details are copies of bin/ci-job's SUITE_HELD and CHEAPER_FAILED (the two files share no import).
READY_CHEAP_FLAGS = ("--cheap-first", "--hold-suites")

READY_CHEAPER_FAILED_DETAIL = "a cheaper ready check failed first"

READY_HELD_DETAIL = "held until the cheaper ready checks of every job have passed"

CHEAP_UNSTARTED_LINE = _m.re.compile(r"^(?:not run|held)\s+(.+): (?:%s|%s)$" % (_m.re.escape(READY_CHEAPER_FAILED_DETAIL), _m.re.escape(READY_HELD_DETAIL)))


def step_skip(detail):
    """-> the skip text (`an action (uses: X); CI runs it`, or `CI's scope job skips it for this diff (.github/scripts/ci-scope.sh)`) when the first line of an unknown row's `detail` is ci-job's detail for a listed
    action step it cannot run, or for a listed step the scoped run skips, else None.
    Every other unknown (an absent name, a timeout, a crash, a run step missing a tool, a step skipped by any other if:) reads None, so it still refuses."""
    first = (detail.splitlines() or [""])[0]
    m = ACTION_NOT_RUN_DETAIL.fullmatch(first) or SCOPE_SKIP_DETAIL.fullmatch(first)
    return m.group(1) if m else None

STEP_LINE = _m.re.compile(r"^(PASS \(cached\)|PASS \(carried\)|PASS|FAIL|SKIP|skipped|unknown|not run)\s+(.*)$")  # PASS (cached): a pass that ci-job's rerun cache answered; PASS (carried): one that its carry served


def step_verdicts(raw, checks, state):
    """-> one (verdict, name, detail) per declared check, read from ci-job's stdout lines `raw`, each check by its own line alone: `pass` for a PASS or PASS (cached) line, or a SKIP
    line (the step ran and skipped tests, exit 0: bin/ci-job's verdict list), `fail` for a FAIL line, `unknown` for any other line (a `skipped` or `not run` line
    means the step did not run) and for a check with no line at all, even when ci-job exited 0: a step it never printed was not proven.
    `state` is ci-job's own verdict. It does not change a line: in a failing run a PASS line stays pass and a FAIL line stays fail, so the lines name which
    step broke. The caller (run_ready_checks) refuses on any state other than "pass", whatever the lines read."""
    rows = []
    for name in checks:
        at = next((i for i, m in enumerate(STEP_LINE.match(l.rstrip()) for l in raw) if m and (m.group(2) == name or m.group(2).startswith(name + ":"))), None)
        hit = STEP_LINE.match(raw[at].rstrip()) if at is not None else None
        word = hit.group(1) if hit else None
        detail = hit.group(2)[len(name):].lstrip(": ") if hit else f"ci-job printed no line for this check (ci-job: {state})"
        if hit:  # the indented lines under it: a local action's own output, which ci-job prints under a step that is not a pass (bin/ci-job local_action)
            under = [l.rstrip() for l in raw[at + 1:]]
            detail = "\n".join([detail, *under[:next((i for i, l in enumerate(under) if not l.startswith("  ")), len(under))]])
        if word in ("PASS", "PASS (cached)", _m.CARRIED_STATE):
            rows.append(("pass", name, detail))
        elif word == "SKIP":
            rows.append(("pass", name, "the step ran and skipped tests: " + detail))
        elif word == "FAIL":
            rows.append(("fail", name, detail))
        else:
            rows.append(("unknown", name, detail))
    return rows

def debt_verdict(wt, base, host, info):
    """-> (verdict, "debt retire", detail): the debt-close lint (debt_check) on the tree `wt`. Unread and any read that could not run are unknown, a Dropped finding is a fail."""
    try:
        _m.debt_check(wt, f"origin/{base}", host, info)
    except _m.Unread as e:
        return "unknown", "debt retire", " ".join(str(e).split())
    except _m.Dropped as e:
        return "fail", "debt retire", "\n".join(str(e).splitlines()[:-1]).strip()  # without the cite line
    except (_m.Stop, _m.subprocess.TimeoutExpired, OSError) as e:
        return "unknown", "debt retire", " ".join(str(e).split())
    return "pass", "debt retire", ""

CLASH_ROW_NAME = "open-PR clash"  # the name of the clash row in the pre-ready run's rows


def clash_verdict(root, n, base, host, info, draft_idle=True):
    """-> (verdict, CLASH_ROW_NAME, detail): the head of PR `n` against every other open PR on `base`, by cross_measure with scope PRE_READY_CLASH_SCOPE. A head that does not merge
    clean with the base, a failed list read, a fetch that failed and any pair git cannot read are unknown, never a pass."""
    name = CLASH_ROW_NAME
    try:
        fetched = {}
        why = _m.merge_reason(root, n, base, info["head"], fetched)
        if why is not None:  # a head that conflicts with its base: its clashes would come through the base, so the read proves nothing. unknown, never a pass
            return "unknown", name, (why if _m.is_unknown_reason(why) else f"{why}: the head conflicts with {base}, so its clash with the other open PRs is not read. Merge {base} into the lane, push, and run again")
        fails, reports, stop = _m.cross_measure(root, info["head"], n, info.get("body", ""), host, (), base, fetched, True, scope=PRE_READY_CLASH_SCOPE, draft_idle=draft_idle)
    except (_m.Stop, _m.subprocess.TimeoutExpired, OSError, ValueError) as e:  # ValueError: gh printed a reply that is not JSON
        return "unknown", name, " ".join(str(e).split())
    if fails:
        return "fail", name, "\n".join(fails)
    if stop:
        return "unknown", name, stop
    if not reports:
        return "pass", name, ""
    shown = reports[:PRE_READY_REPORT_LINES]
    more = [f"  and {len(reports) - len(shown)} more clash(es) not counted"] if len(reports) > len(shown) else []  # cut-ok: the line says how many clashes the cut leaves out; hooks/cut_list.py would change the printed text (debt cut-lists-lack-totals)
    return "pass", name, "\n".join([f"{len(reports)} clash(es) not counted:", *shown, *more])

def ready_diff_rows(m):
    """-> the rows `bin/cheap-lints --diff` runs: every `merge.readyChecks` row (the one list, never a copy) except those named in `merge.readyDiffSkip`, the rows that cannot run on a lane's
    laptop tree, each with its reason. `m` is the stamp's merge block. A repo with no readyDiffSkip runs every row; one with no readyChecks gets None."""
    rows = m.get("readyChecks")
    return [r for r in rows if r not in m.get("readyDiffSkip", {})] if rows else None

def ready_list_at_head(wt, checks):
    """-> (kept, dropped): `checks` (main's merge.readyChecks) less each name that the head in `wt` retires. A name is retired only when the head's own merge.readyChecks lacks it
    AND its bare CI step name stands nowhere inside the block of the job it names, in any workflow file of the head (`<job>:<step>` names its job; a bare name is a CI step of job `checks`), by a plain text search of that block:
    ci-job would only answer `no step ... has this name`, and the pull request could never go ready. A CI step moved to another job is retired the same way. Any text of the block holds the name: a CI step's name, or the job's own `name:` or `needs:` text.
    When no workflow file of the head holds the named job, the bare CI step name is searched in every workflow file instead: a miss fails towards running the check.
    The search reads no YAML, so any spelling of a live step that keeps the name's text (quoted, trailing comment, flow map, other spacing) holds the name, and a mention in a comment holds it too.
    A head list or workflow that cannot be read retires nothing (ci-job then reads unknown), and a list that would retire every name retires none, so a run is never empty.
    Names the head adds to its list are not run: the list is main's (load_config reads the base only).
    Cost: one stamp read; the workflow files are read only when a name is missing from the head's list."""
    _m.sys.path.insert(0, _m.os.path.join(_m.os.path.dirname(_m.os.path.abspath(__file__)), "..", "lint"))
    from workflow_steps import job_block  # the one home of the job-block reader
    try:
        with open(_m.os.path.join(wt, _m.DEFAULT_CONFIG), encoding="utf-8") as f:
            own = _m.json.load(f)["merge"]["readyChecks"]
        if not isinstance(own, list):
            return checks, []
        gone = [c for c in checks if c not in own]
        if not gone:
            return checks, []
        folder = _m.os.path.join(wt, ".github", "workflows")
        texts = []
        for n in sorted(_m.os.listdir(folder)):
            if n.endswith((".yml", ".yaml")):
                with open(_m.os.path.join(folder, n), encoding="utf-8") as f:
                    texts.append(f.read())
    except (OSError, UnicodeError, ValueError, KeyError, TypeError):
        return checks, []

    def stands(name):
        m = READY_JOB_PREFIX.match(name)
        job, step = (m.group(1), m.group(2)) if m else ("checks", name)
        blocks = [b for b in (job_block(t, job) for t in texts) if b is not None]
        return any(step in b for b in blocks) if blocks else any(step in t for t in texts)

    dropped = [c for c in gone if not stands(c)]
    if len(dropped) == len(checks):
        return checks, []
    for name in dropped:
        _m.say(f"merge: left out ready check {name}: the head's merge.readyChecks drops it and the block of its job in the head's workflow files holds no text of that name {READY_CHECKS_CITE}")
    return [c for c in checks if c not in dropped], dropped

def base_read_phrases(wt, base, failing, body=None):
    """-> {declared name: the base phrase of its failing row} for `failing`, a list of (declared name, job, bare step name) of ready checks that FAILed in the tree `wt`.
    The one home of the base read: each check runs once (`--step`), through ci_job_run in one detached worktree of the merge base of HEAD in `wt` and origin/`base`
    (add_worktree), which is dropped on every path. The tip of the base is not read: a checkout behind it would blame the change for what the base gained since. The worktree has the repo's history, so a check that reads git sees what it sees on the base. It never touches `wt`: no checkout, no index write.
    The copy holds no packages, so each install step above the check in its job (installs_before), listed in merge.readyChecks or not, runs in the same ci-job run, once per job; a pip install does not run.
    A check that does not pass where one of those installs did not pass reads `base not read: install step <X> did not pass on <sha9>`; an install that CI skips (its if: reads false) blocks nothing.
    The phrase is `passes on <sha9>: this change broke it`, `also fails on <sha9>` (the sha9 of the merge base), or `base not read: <reason>`, the last for a base that is absent, a base
    with no merge base (`git merge-base` empty or non-zero: no copy is made), a copy that cannot be made, and a run that is unknown (a crash, a timeout, no line for the check). It never guesses: only a PASS or a FAIL line of the check itself names the base. The phrase lifts nothing; the caller keeps the row a fail.
    ci-job's rerun cache serves a passing base (the same merge base commit in another tree hits); a fail is not saved, so it runs again.
    Cost: a base with no failing check costs nothing. Otherwise one `git rev-parse`, one `git merge-base`, one worktree add and remove, one ci-job run per failing check, and in those runs each install step above a failing check once per job."""
    if not failing:
        return {}
    from workflow_steps import installs_before, job_block, job_workflow  # here, not at the top: merge.py rebinds each top-level name of this file

    def base_installs(copy, job, step):  # the install steps above `step` in the copy; [] when its workflow cannot be read, which ci-job then says itself
        path, _ = job_workflow(copy, job)
        if not path:
            return []
        try:
            with open(path, encoding="utf-8") as f:
                return installs_before(job_block(f.read(), job), step)
        except (OSError, UnicodeError):
            return []

    skipped_step = "--step named it, but it did not run (skipped)"  # how ci-job's detail opens for a named step its if: skips (a copy, as SCOPE_SKIP_DETAIL is)
    c, sha = _m.git(wt, "rev-parse", "--verify", "-q", f"origin/{base}^{{commit}}")
    if c or not sha:
        return {declared: f"base not read: origin/{base} is absent" for declared, _, _ in failing}
    c, sha = _m.git(wt, "merge-base", "HEAD", f"origin/{base}")
    if c or not sha:
        return {declared: f"base not read: HEAD and origin/{base} share no merge base" for declared, _, _ in failing}
    tmp = copy = None
    phrases = {}
    try:
        try:
            tmp, copy = _m.add_worktree(wt, sha)
        except (_m.Stop, OSError, _m.subprocess.SubprocessError) as e:
            return {declared: f"base not read: no copy of {sha[:9]} ({' '.join(str(e).split())[:120]})" for declared, _, _ in failing}
        ran = {}  # (job, step) -> (verdict, detail) of each step run in the copy, so an install runs once per job
        for declared, job, bare in failing:
            above = base_installs(copy, job, bare)
            names = [s for s in [*above, bare] if (job, s) not in ran]
            if names:
                raw = []
                try:
                    state = _m.ci_job_run(copy, job, "--pinned", *[a for s in names for a in ("--step", s)], "--base", f"origin/{base}", raw=raw, pr_body=body)[0]
                    got = step_verdicts(raw, names, state)
                except (_m.Stop, OSError, _m.subprocess.SubprocessError) as e:
                    got = [("unknown", s, str(e)) for s in names]
                ran.update({(job, s): (v, d) for v, s, d in got})
            verdict, detail = ran[job, bare]
            broken = next((s for s in above if ran[job, s][0] != "pass" and not ran[job, s][1].startswith(skipped_step)), None)
            if verdict == "pass":
                phrases[declared] = f"passes on {sha[:9]}: this change broke it"
            elif broken:
                phrases[declared] = f"base not read: install step {broken} did not pass on {sha[:9]}"
            elif verdict == "fail":
                phrases[declared] = f"also fails on {sha[:9]}"
            else:
                phrases[declared] = f"base not read: {' '.join(detail.split())[:120] or 'ci-job gave no verdict'}"
    finally:
        if tmp:
            try:
                _m.drop_worktree(wt, tmp, copy)
            except (OSError, _m.subprocess.SubprocessError):
                _m.shutil.rmtree(tmp, ignore_errors=True)
    return phrases

def pre_ready_rows(wt, n, base, checks, pre, body=None, part=None, passed_before=False):
    """The pre-ready run. When `pre` is (root, host, info), it reads the open-PR clash of the PR's head info["head"] first (clash_verdict). A clash that fails or reads unknown starts no ci-job run: it prints its row, then the debt answer, then one
    `not run NAME: it needs a ci-job run here, and the open-PR clash must clear first` line per check of `checks`. The debt answer is the debt-close lint's own row for a head that closes no debt, and a `not run debt retire: ...` line
    for a head that closes one, or whose close could not be read; `part` "checks" prints none. -> ([the clash row, the debt row if the lint ran], (the clash verdict, [], [])). The state is that verdict, fail or unknown, so a caller that reads only the state cannot pass it; run_ready_checks refuses on the rows.
    Otherwise it runs one ci-job run per job of `merge.readyChecks` `checks` in the tree `wt` (ready_job_groups), then, when `pre` is given, the debt-close lint of the head (it reads the head through `wt`'s git), once.
    `part` (with `pre`): "checks" runs everything but the debt-close lint, and "debt" runs the debt-close lint alone, with no clash read and no ci-job run. The draft step runs "checks" alone when the merge queue judges the close (queue_judges_close).
    The ready pass (`pre` given, and not the read-only run of fast_checks) runs in two phases (decision lanes-run-no-full-ci-job, the two phases): each job's first run passes `--cheap-first --hold-suites`, so bin/ci-job runs only that job's no-suite steps and holds its suite steps.
    When every no-suite step of every job passed, each job with held suite steps gets a second run of those steps alone. Otherwise no suite step and no debt-close lint runs: the row lines are followed by one `not run NAME: a cheaper ready check failed first` line per suite check and one for `debt retire`.
    A run with no `pre` (bin/cheap-lints) or a `pre` whose fourth item is False (fast_checks) passes neither option and runs each job once, in the order given. Prints one verdict line per check, `pass NAME`, `skip NAME: why` (a listed action step this tool cannot run, or a listed step CI's scope job skips for this diff, step_skip; counted only when another listed step passes, in this run or, with `passed_before`, in the covered rows), `fail NAME: why` or `unknown NAME: why`, all before any
    refusal; NAME is the declared entry. A `fail` line also names its base read, `fail NAME (passes on <sha9>: this change broke it): why`, `(also fails on <sha9>)` or `(base not read: <reason>)` (base_read_phrases); the row stays a fail whatever it says.
    -> (rows, (state, lines, log)): rows of (verdict, name, detail), and the jobs' ci_job_run answers combined: state fail over unknown over pass, lines and log joined.
    Each job's steps are read from that job's own lines, so a step name two jobs hold reads only its own job.
    The head run is scoped (`ci-job --scoped`): a row whose scope flag reads false for this diff is a `skip` line, as CI skips it; the base read of a failing check is not.
    Each job's run gets the PR body (info["body"], else `body`, which a run with no `pre` passes) as PR_BODY, which the records-and-rules step (actions/claude-md-cites, a ready check by name) reads; with no body it reads unknown when it finds a gap.
    Cost of the six cheap checks (Hook catalog check, Retired names, Silent undo check, Ruling kind check, the Skill model rows and Project-ops roles fixture suites), measured through bin/ci-job on one machine, one run each: 1.4 s, 3.9 s, 2.4 s, 0.3 s, 7.1 s and 14.9 s, 30.0 s in all, no run past 20 s (the Glossary fixture suite, 112.4 s, is left out of the list). The Code check step (actions/code-check/code_check.py, ruff, mypy, ShellCheck and the comment check) is listed too: 13.6 s with the pinned tools cached, 0.2 s on a cached rerun (one local run, 14:33 CST Nov 24 2026); a first run on a machine with no cached tools is unmeasured. It joins the checks job's one ci-job run as one more step; it needs pipx, and with pipx absent it reads unknown. A machine with pipx but no cached tools and no network reads fail, not unknown: code_check.py names only a missing pipx or npx as "could not start". They join the checks job's own ci-job runs (its first run, or its second when the step runs a test file): the checks job starts ci-job twice in the ready pass, and the six add no start beyond those two; each step is one bin/verdict start and one shell, as every named step is. The silent-undo and ruling-kind steps read the base and head sha ci-job sets, the catalog step reads GITHUB_BASE_REF. No gh call and no GitHub read (merge/test_lane_lint.py test_six_cheap_checks_start_the_checks_job_twice_and_read_no_github).
    Cost: one ci-job run per job; in the ready pass, with both jobs' first phases passing, each job that holds steps starts ci-job twice, and a first-phase miss adds no start (a ready check that names a local action adds no run of its own: its three probe steps are three bin/verdict starts and shells inside that run, a git diff, and one live GitHub read per Facts claim, which reads unknown when it fails), one debt-close lint (a scratch worktree and one Retire test run per closed debt), one cross_measure; for failing checks only, one worktree of the base, one more ci-job run per failing check and the installs above it (base_read_phrases), none for a pass; no file but ci-job's log and the temporary worktrees."""
    clash = None
    if pre and part != "debt":
        root, host, info, *act = pre  # a fourth item False is the read-only run (fast_checks): an idle red clash is read, never drafted
        clash = clash_verdict(root, n, base, host, info, draft_idle=act[0] if act else True)
        if clash[0] != "pass":  # the cheap read comes first: a counted clash refuses before any ci-job run is spent
            rows, waits = [clash], []
            if part != "checks":  # under "checks" the merge queue judges the close, so no debt line
                closes = closes_a_debt(wt, base, info, unread=None)
                if closes is False:  # no Retire test to run: the lint is cheap
                    rows.append(debt_verdict(wt, base, host, info))
                else:
                    why = "whether this head closes a debt could not be read" if closes is None else "this head closes a debt, so its Retire test would run here"
                    waits.append(f"not run debt retire: {why}, and the open-PR clash must clear first")
            _m.say(*[f"{v} {name}" + (f": {d}" if d else "") for v, name, d in rows], *waits,
                   *[f"not run {name}: it needs a ci-job run here, and the open-PR clash must clear first" for name in checks])
            return rows, (clash[0], [], [])
    body_ = pre[2].get("body") if pre else body  # the records-and-rules check reads the body; a body that is None is unread, and its probe reads unknown
    cheap_first = bool(pre) and (pre[3] if len(pre) > 3 else True)  # the ready pass only: the cheap-lints rows and --fast-checks (a fourth item False) keep their order
    groups = {} if part == "debt" else ready_job_groups(checks)

    def job_args(job, group, *flags):  # scoped: a row CI's scope job skips for this diff is skipped here; the base read and combine_train stay unscoped
        return [job, "--pinned", *[a for _, bare in group for a in ("--step", bare)], "--base", f"origin/{base}", "--scoped", *flags]

    def job_outcome(group, raw, state):
        """-> (state, rows, (state, rows) as read before the skip read) of one job's `group` of checks, from its ci-job answers."""
        job_rows = [(v, declared, d) for (v, _, d), (declared, _) in zip(step_verdicts(raw, [bare for _, bare in group], state), group)]
        skips = [i for i, (v, _, d) in enumerate(job_rows) if v == "unknown" and step_skip(d)]
        # An unknown job whose every unknown line is a listed action step the tool cannot run, and whose other rows all pass, reads as a pass with those steps skipped.
        skippable = state == "unknown" and skips and len([l for l in raw if l.startswith("unknown")]) == len(skips) and all(v in ("pass", "unknown") for v, _, _ in job_rows)
        if skippable:
            return "pass", [("skip", n_, step_skip(d)) if i in skips else (v, n_, d) for i, (v, n_, d) in enumerate(job_rows)], (state, job_rows)
        return state, job_rows, (state, job_rows)

    runs = {}  # job -> [ci-job stdout lines, state, FAIL or unknown lines, log, the declared checks ci-job did not start (held, or not run behind a failed no-suite check)]
    for job, group in groups.items():
        raw = []
        state, job_lines, job_log, _ = _m.ci_job_run(wt, *job_args(job, group, *(READY_CHEAP_FLAGS if cheap_first else ())), raw=raw, pr_body=body_)
        by_bare = dict((bare, declared) for declared, bare in group)
        unstarted = [by_bare[m.group(1)] for m in map(CHEAP_UNSTARTED_LINE.match, raw) if m and m.group(1) in by_bare]
        runs[job] = [raw, state, job_lines, job_log, unstarted]
    missed = []  # the declared suite checks that no run started because a no-suite check of some job did not pass
    stopped = False
    if cheap_first:  # no suite check of any job starts before every no-suite check of every job has passed
        stopped = any(job_outcome([e for e in group if e[0] not in runs[job][4]], runs[job][0], runs[job][1])[0] != "pass" for job, group in groups.items())
        if stopped:
            missed = [d for r in runs.values() for d in r[4]]
        else:
            for job, group in groups.items():
                held_group = [e for e in group if e[0] in runs[job][4]]
                if held_group:
                    raw = []
                    state, job_lines, job_log, _ = _m.ci_job_run(wt, *job_args(job, held_group), raw=raw, pr_body=body_)
                    r = runs[job]
                    r[0], r[2], r[3], r[4] = r[0] + raw, r[2] + job_lines, r[3] + job_log, []
                    r[1] = "fail" if "fail" in (r[1], state) else "unknown" if "unknown" in (r[1], state) else "pass"
    rows, states, lines, log, held = [], [], [], [], []  # held: each job's ci-job state and rows before a skip is read
    for job, group in groups.items():
        raw, state, job_lines, job_log, unstarted = runs[job]
        state, job_rows, before = job_outcome([e for e in group if e[0] not in unstarted], raw, state)
        held.append(before)
        states.append(state)
        lines += job_lines
        log += job_log
        rows += job_rows
    if not passed_before and any(v == "skip" for v, _, _ in rows) and not any(v == "pass" for v, _, _ in rows):  # every listed step is unrunnable: nothing ran, so nothing passed
        states, rows = [s_ for s_, _ in held], [r for _, job_rows in held for r in job_rows]
    state = "fail" if "fail" in states else "unknown" if "unknown" in states else "pass"
    where = {declared: (job, bare) for job, group in groups.items() for declared, bare in group}
    based = base_read_phrases(wt, base, [(name, *where[name]) for v, name, _ in rows if v == "fail" and name in where], body_)  # a failing row names its base; the row stays fail
    if pre:
        rows += [debt_verdict(wt, base, pre[1], pre[2])] if part == "debt" else [clash] if stopped or part == "checks" else [debt_verdict(wt, base, pre[1], pre[2]), clash]  # a stopped pass runs no debt retire
    out = [f"{v} {name}" + (f" ({based[name]})" if v == "fail" and name in based else "") + (f": {d}" if d else "") for v, name, d in rows]
    out += [f"not run {name}: {READY_CHEAPER_FAILED_DETAIL}" for name in [*missed, *(["debt retire"] if pre else [])] if stopped]
    if out:  # no row (every ready row was read from the draft run, and no `pre`) prints no blank line
        _m.say(*out)
    return rows, (state, lines, log)

def run_ready_checks(wt, n, base, checks, remedy="Fix it on the branch, push, and run --confirm again.", pre=None, covered=None, body=None, part=None, named=None, caller=None, source="read from the draft run on GitHub"):
    """The ready checks of the draft step: run the repo's `merge.readyChecks` through ci-job in the tree `wt`, which holds what the step
    would push (the merge of the head with the base, for a PR whose base is not the default branch: open_merge_worktree). One ci-job run per job, and a second for each job that lists a suite check, which runs only when every no-suite check of every job passed (pre_ready_rows).
    Returns on a pass; a FAIL or an unknown raises Stop, and no flag lifts it. `checks` is a non-empty list.
    A listed action step this tool cannot run, and a listed step CI's scope job skips for this diff (step_skip), are skipped, each with one `skip` line and a count on the pass line (READY_PASS_SKIPPED_FMT), when another listed step passes, a covered one too.
    `remedy` is the route the refusal names: the draft step's by default.
    `named`: the sha the verdict lines name in place of the tree's HEAD (the waiting run names the lane's head, never its scratch commit).
    `caller`: the lane's checkout for a run with no `pre`, where `wt` is a scratch tree: the disk floor's sweep keeps the tree it names.
    `body`: the pull request's body for a run with no `pre` (pre_ready_rows). `part` is pre_ready_rows': "checks" or "debt" prints no pass line, and the caller says the returned line once every part it runs has passed. -> the pass line, which a run with no `part` has said.
    A FAIL is a LintFail, with the step lines and the log; an unknown is a plain Stop.
    `pre` is (root, host, info) for the pre-ready run: it reads the open-PR clash first (pre_ready_rows), then the debt-close lint, and any of them that is not a pass refuses the same way.
    `covered` is {declared row: (verdict, link)} of the rows the draft run on GitHub already ran on this head (draft_ready_read), or a lane lint ran; `source` says on each such row's line where its verdict was read. A "pass" or "skip" row there is not run again; a "fail" row refuses, as a failed local row does,
    before any local run. The pass line still names every row of `checks`, and counts a covered skip. Every other row runs here, as when `covered` is empty.
    A clash that is not a pass refuses before any ci-job run: the covered rows and pre_ready_rows' clash lines are the whole output, and the refusal names each row that is not a pass. Otherwise every verdict line is printed before the refusal.
    The first act is the disk floor (refuse_full_disk: a full disk refuses before the wait and before any ci-job run; owner, 22:58 CST Dec 6 2026), then the CPU wait (guard_load_brake.wait_for_cpu, caller `ready-checks`; owner, 19:01 CST Dec 6 2026, picked "Lint and ready checks wait on CPU"): no local test run starts while the CPU is over the brake's limit.
    There is no wait when no local test run follows: `covered` holds every row, and the call runs no debt-close lint of a head that closes a debt (closes_a_debt): `part` "checks" runs none."""
    short = named[:9] if named else _m.git(wt, "rev-parse", "--short=9", "HEAD")[1]
    if part != "debt":  # the second part is the debt lint alone: the floor and the wait were met by the first
        _m.refuse_full_disk(pre[0] if pre else caller or wt, "the ready checks", "need room to run")
        checks, _ = ready_list_at_head(wt, checks)  # the checks part only: the debt part runs no ci-job step, and its line is never said
        covered = {c: v for c, v in (covered or {}).items() if c in checks}
        red = [f"fail {c}: failed in the draft run on GitHub {link}".rstrip() for c, (v, link) in covered.items() if v == "fail"]
        if red:  # a covered fail refuses before the CPU wait: no local run follows it
            raise _m.LintFail("\n".join([f"the ready checks of {short} against {base} FAIL in the draft run on GitHub:", *red,
                                      f"#{n} stays a draft and nothing was pushed. {remedy} {READY_CHECKS_CITE}"]), red, [])
        # The wait is for a local test run: a ready row no draft run covered, or the Retire tests of a debt-close lint this call runs.
        if any(c not in covered for c in checks) or part != "checks" and pre and closes_a_debt(wt, base, pre[2]):
            import guard_load_brake  # here, not at the top: it loads part of the guard set, as mutate_load_per_cpu does
            guard_load_brake.wait_for_cpu("ready-checks")  # the brake's one CPU wait, before any local test run
        if covered:
            _m.say(*[f"{v} {c}: {source} {link}".rstrip() for c, (v, link) in covered.items()])
    covered = covered or {}
    rows, (state, lines, log) = pre_ready_rows(wt, n, base, [c for c in checks if c not in covered], pre, body, part,
                                        passed_before=any(v == "pass" for v, _ in covered.values()))
    clashed = any(name == CLASH_ROW_NAME and v != "pass" for v, name, _ in rows)  # pre_ready_rows stopped at the clash: no job ran, so the bad-row refusal below names it
    if state != "pass" and not clashed:
        message = "\n".join([f"the ready checks of {short} against {base} {'FAIL' if state == 'fail' else 'are unknown, not a pass'}:", *lines, *log,
                             f"#{n} stays a draft and nothing was pushed. {remedy} {READY_CHECKS_CITE}"])
        raise _m.LintFail(message, lines, log) if state == "fail" else _m.Stop(message)
    bad = [r for r in rows if r[0] not in ("pass", "skip")]
    if bad:
        failed = any(v == "fail" for v, _, _ in bad)
        message = "\n".join([f"the pre-ready run of {short} against {base} {'FAILs' if failed else 'is unknown, not a pass'}: " + ", ".join(f"{v} {name}" for v, name, _ in bad) + ".",
                             f"#{n} stays a draft and nothing was pushed. {remedy} {READY_CHECKS_CITE}"])
        raise _m.LintFail(message, [f"{v} {name}: {d}" for v, name, d in bad], []) if failed else _m.Stop(message)
    skipped = sum(v == "skip" for v, _, _ in rows) + sum(v == "skip" for v, _ in covered.values())
    line = READY_PASS_SKIPPED_FMT.format(checks=", ".join(checks), sha=short, skipped=skipped) if skipped else READY_PASS_FMT.format(checks=", ".join(checks), sha=short)
    if not part:
        _m.say(line)
    return line

def close_replaced(host, n, info):
    """Close each open pull request that pull request `n` names as replaced, with a pointer comment to `n` posted first (a retry after a refused close
    posts a second pointer; a retry after a refused comment closes nothing without one). Cost: one read of the open list, then one comment and one
    close for each open one, only at --ready. A batch integration PR's lanes close after it merges (close_members_after_merge), not here."""
    done = _m.open_named(host, info, n)
    for m in done:
        host.post_comment(m, f"{_m.REPLACED_MARKER}\nReplaced by #{n}, which carries this work. This PR is closed and its branch stays. The tool reopens it when the lane is dropped from the batch; otherwise reopen it by hand if #{n} is dropped.")
        host.set_pr_state(m, "closed", n)
    if done:
        _m.say(f"merge: closed {', '.join(f'#{m}' for m in done)} as replaced by #{n}. Each branch stays; the tool reopens a lane dropped from the batch, and any other is reopened by hand. {_m.REPLACED_CITE}")

def open_merge_worktree(root, info, base, host=None, n=None, announce=False):
    """The dry merge: a detached, locked worktree on the merge of the PR's head with origin/<base>, built from merge_tree's written tree and one commit-tree
    (parents: the head, then the base tip), never a branch or a ref. -> (tmp, wt), the same pair as add_worktree; drop it with drop_worktree. When the head
    already holds the base tip the merge is the head's own tree, and the worktree is at the head. `announce` (the draft step) says READY_DRY_FMT when it
    makes a dry merge commit, so the guard maps a ready result on that commit to the head. A conflict raises Stop `fail merge with <base>` with the
    conflicted paths; a read that cannot run raises Stop `unknown merge with <base>`. Fetches as open_worktree does (fetch_pr_head); pushes nothing.
    Cost: two fetches, four git starts (merge-tree, its two rev-parse, and the date read of merge_dates), one commit-tree, one worktree."""
    info = _m.fetch_pr_head(root, info, base, host, n)
    head, tip = info["head"], f"refs/remotes/origin/{base}"
    state, tree, files = _m.merge_tree(root, head, tip)
    if state == "conflict":
        raise _m.Stop(f"fail merge with {base}: the head {head[:9]} conflicts with it in {', '.join(files) or '(no file name read)'}. Merge {base} into the lane, push, and run again. Nothing was pushed. {READY_CHECKS_CITE}")
    if state == "unknown":
        raise _m.Stop(f"unknown merge with {base}: {files[0]}. Run again. Nothing was pushed. {READY_CHECKS_CITE}")
    if tree == _m.git(root, "rev-parse", f"{head}^{{tree}}")[1]:
        return _m.add_worktree(root, head)
    c, sha = _m.sh(["git", "-C", root, "-c", "user.name=merge", "-c", "user.email=merge@localhost", "commit-tree", tree, "-p", head, "-p", tip, "-m", f"dry merge of {head[:9]} into {base}"],
                env=_m.merge_dates(root, head, tip))  # fixed dates: a rerun on one head and one tip builds the same commit, so ci-job's saved pass (keyed on HEAD) is read
    if c:
        raise _m.Stop(f"unknown merge with {base}: git commit-tree failed: {sha}. Run again. Nothing was pushed. {READY_CHECKS_CITE}")
    if announce:
        _m.say(READY_DRY_FMT.format(head=head[:9], base=base, dry=sha[:9]))
    return _m.add_worktree(root, sha)

def fast_checks(root, cfg, n, host, info):
    """`merge <pr> --fast-checks`: the pre-ready run on a dry merge of the PR onto origin/<base> (open_merge_worktree), read-only. Prints one verdict line per check,
    `pass NAME`, `fail NAME: why` or `unknown NAME: why`, and returns 0 only when every line is a pass, else 1. A clash that is not a pass runs no ready check: it prints its row, the debt answer and `not run NAME` lines (pre_ready_rows). Takes no lock, pushes nothing, marks nothing ready,
    posts no comment, and builds no records page. A repo with no merge.readyChecks prints one line `unknown pre-ready: no merge.readyChecks declared` and exits 1:
    a run that checked nothing is not a pass (the draft step keeps its "runs none" line). Works on a draft or a ready PR.
    It waits for the CPU first, as run_ready_checks does with a row left to run (caller `ready-checks`, no time cap). It keeps the wait and runs every row, with no `ready-rows` word and no read of the draft run: it is the run a person asks for to
    see a failure here before the push (the head may have no draft run yet), so it never leaves a row to GitHub.
    Cost, "read-only" meaning no push, no lock, no ready mark, no comment, no ref: the fetch writes refs/remotes/origin/* and FETCH_HEAD (fetch_pr_head, merge_reason, cross_measure),
    the dry merge adds merge-tree and commit-tree objects to the object store, and `git worktree add` writes .git/worktrees/<name> (removed at the end). Starts: one ci-job run per job,
    one debt-close lint (a scratch worktree and one Retire test run for each closed debt: lint/check_debt_retire.py `scratch`), one open-PR clash (cross_measure's cost). Files: ci-job's log,
    the two temporary worktrees, nothing in the repo tree."""
    checks = cfg.get("merge", {}).get("readyChecks")
    if not checks:
        _m.say("unknown pre-ready: no merge.readyChecks declared")  # a run that checked nothing is not a pass: exit 1
        return 1
    base = info["base"]
    tmp, wt = open_merge_worktree(root, info, base)
    try:
        try:
            run_ready_checks(wt, n, base, checks, remedy="Fix it on the branch and push; nothing was changed by this run.", pre=(root, host, info, False))
        except _m.Stop as e:  # the verdict lines are printed: the refusal text follows on stderr, exit 1
            print("merge: " + "\n".join(str(e).splitlines()[:-1]), file=_m.sys.stderr)  # without the draft step's "stays a draft" line
            return 1
    finally:
        _m.drop_worktree(root, tmp, wt)
    return 0

def draft_run_verdict(root, host, info, base, head, exempt=_m.waits_on_no_check):
    """-> (state, lines) of the draft run of lane-touched-tests on `head`, from one check-runs read (Host.draft_run_state). A batch integration PR has no draft run of its own
    (a lane's run is the proof), so it reads none. A base, or a setup head whose own stamp, has a merge.requiredChecks value that `exempt` accepts reads none either, and the
    local lint steps are the whole proof (decision private-repos-no-ci). Both are a pass with no lines. Lane lint exempts "none" and "first-proof" (the default); the ready pass
    exempts "none" only, as CI is live under "first-proof". An unknown run on a ready pull request adds the return-to-draft remedy to its lines: lane-touched-tests skips a ready one."""
    if _m.is_integration_pr(info):
        return "pass", []
    with _m.contextlib.redirect_stdout(_m.io.StringIO()):  # load_config says its defaults; only requiredChecks is read here
        no_draft_run = exempt(_m.load_config(root, base, _m.DEFAULT_CONFIG, " " + _m.LANE_LINT_CITE, head=head)["merge"].get("requiredChecks"))
    state, lines = ("pass", []) if no_draft_run else host.draft_run_state(head)
    if state == "unknown" and not info["draft"]:
        lines = [*lines, f"The pull request is ready, and lane-touched-tests runs only on a draft. {_m.DRAFT_ROUTES}. Mark it ready again with `merge <pr> --ready` after that run."]
    return state, lines

# Rows the draft run of `checks.yml` never stands for: {bare step name: reason}. Each reason cites an existing decision (lint/test_ready_rows_lockstep.py reads the shape).
DRAFT_READY_NOT_READ = {
    RECORDS_STEP: "reads the PR body, which an edit changes with no new checks run; the body-edit workflow covers it, and draft_ready_read reads that run's status only when its hash is the body held now (decision `lanes-run-no-full-ci-job`)",
}


def bare_row(row):
    """The step name of a readyChecks row: `<job>:<step>` names its job, any other row is the step."""
    m = READY_JOB_PREFIX.match(row)
    return m.group(2) if m else row

ReadyLoad = _m.collections.namedtuple("ReadyLoad", "word per_cpu limit mode critical", defaults=(False,))


def ready_load_word():
    """-> ReadyLoad(word, per_cpu, limit, mode, critical): the load brake's word for the ready rows, from one read of the load, one of the memory pressure and one open of the mode file (guard_load_brake.judge_cpu, caller `ready-rows`).
    `word` is "ci" when the CPU is over the limit or the memory pressure is critical (`critical`): the rows go to the draft run on GitHub, and no wait starts here. On any other word `bin/cheap-lints --diff` runs the rows here, and `merge --ready` runs them unless the `checks` run of the head is unfinished. An unread load, a platform with no limit row and a limits file that cannot be read judge ok.
    `limit` is the limit in force, read only when the CPU is over. `merge --ready` and `bin/cheap-lints --diff` both ask this one helper."""
    import guard_load_brake  # here, not at the top: it loads part of the guard set (as run_ready_checks does)
    per_cpu = guard_load_brake.read_load_per_cpu()
    judged = guard_load_brake.judge_cpu(per_cpu, "ready-rows")
    limit = guard_load_brake.cpu_limit(None, judged["mode"]) if judged["cpu"] == "over" else None
    critical = guard_load_brake._critical(guard_load_brake._read_memory_critical)
    return ReadyLoad("ci" if critical else judged["action"], per_cpu, limit, judged["mode"], critical)

def ready_busy_text(load):
    """The clause that names a busy host (a Mac, or a cloud session): critical memory pressure, or the 5-minute load, the limit and the brake mode, as the brake's own lines give them."""
    import guard_load_brake
    host = "this cloud session" if guard_load_brake.is_cloud() else "the Mac"
    if load.critical:
        return f"{host} is under critical memory pressure"
    return f"{host} is over the load brake's limit (5-minute load {load.per_cpu:.2f} per CPU, limit {load.limit if load.limit is not None else '?'}{guard_load_brake.mode_note(load.mode)})"

def records_body_covered(host, info):
    """-> (verdict, link) for the records row from the body-edit workflow's commit status on the head, or None (the row runs here). Covered only when the status is by RECORDS_BODY_CREATOR and its
    description is RECORDS_BODY_HASH plus the sha256 of the UTF-8 bytes of the PR body held now (info["body"], None as ""): a body edited since the run has another hash. success is "pass", failure is "fail".
    A host that cannot read it, a status of any other state and a read that fails (one line, then the row runs here) give None."""
    read = getattr(host, "records_body_status", None)
    if not read:
        return None
    try:
        got = read(info["head"])
    except _m.Stop as e:
        _m.say(f"merge: the records row was not read from the body-edit run of {info['head'][:9]} ({' '.join(str(e).split())[:200]}); it runs here.")
        return None
    if not isinstance(got, tuple) or len(got) != 3:
        return None
    state, description, link = got
    if description != _m.Host.RECORDS_BODY_HASH + _m.hashlib.sha256((info.get("body") or "").encode("utf-8")).hexdigest() or state not in ("success", "failure"):
        return None
    return ("pass" if state == "success" else "fail"), link

def draft_ready_read(host, info, checks):
    """-> (covered, unfinished): `covered` is {declared row: (verdict, link)} of the `checks` the draft run of the head already ran on GitHub (Host.draft_ready_rows), so `merge --ready` runs only the others here,
    and the records row when the body-edit run read the body held now (records_body_covered). `unfinished` is True when the `checks` run of the head has not finished (Host.draft_ready_rows says None).
    A host that cannot read it, a read that fails (a Stop prints one line and runs every row here) and a row the run did not run give no entry: the row runs here as before.
    The rows in DRAFT_READY_NOT_READ are never asked of the `checks` run."""
    covered, unfinished = {}, False
    read = getattr(host, "draft_ready_rows", None)
    if read:
        asked = [c for c in checks if bare_row(c) not in DRAFT_READY_NOT_READ]
        try:
            got = read(info["head"], ready_job_groups(asked))
            covered, unfinished = got or {}, got is None
        except _m.Stop as e:
            _m.say(f"merge: the ready rows were not read from the draft run of {info['head'][:9]} ({' '.join(str(e).split())[:200]}); each runs here.")
    for row in checks:
        if bare_row(row) == RECORDS_STEP and (body_row := records_body_covered(host, info)):
            covered[row] = body_row
    return covered, unfinished

def head_has_draft_workflow(root, head):
    """True when the head's tree holds the draft workflow (Host.DRAFT_WORKFLOW), False when it does not. A read that fails or times out raises UnknownStop: a repo that may have the workflow is
    not read as one without it."""
    try:
        c, out = _m.git(root, "ls-tree", "--name-only", head, "--", _m.Host.DRAFT_WORKFLOW)
    except _m.subprocess.TimeoutExpired as e:
        raise _m.UnknownStop(f"the tree of {head[:9]} could not be read for the draft workflow (timed out after {e.timeout} s), so whether a draft run is owed is unknown, not clear. Run again. {_m.UNKNOWN_CITE}")
    if c:
        raise _m.UnknownStop(f"the tree of {head[:9]} could not be read for the draft workflow ({' '.join(out.split())[:200]}), so whether a draft run is owed is unknown, not clear. Run again. {_m.UNKNOWN_CITE}")
    return bool(out.strip())

def closes_a_debt(wt, base, info, unread=False):
    """True when the head of the PR (info["head"]) deletes or renames out a debt file against origin/<base>: the pre-ready run then starts that debt's Retire test here, so run_ready_checks waits for the CPU.
    A read that cannot run is `unread`, False by default: the debt check, here or in the merge queue run, then reads it again and says why."""
    try:
        debt = _m.load_debt_retire()
    except ImportError:
        return unread
    try:
        return bool(debt.closes(wt, f"origin/{base}", info["head"]))
    except (debt.Unknown, OSError, _m.subprocess.SubprocessError):
        return unread

def queue_judges_close(host):
    """True when the merge queue run judges a debt close, so the draft step runs no debt-close lint: the base has a merge queue and the repo is claude-settings, whose checks.yml runs the Debt retire check on that run
    (decision debt-close-runs-retire). A read that fails is False, so the lint runs here. Cost: at most one rules read (kept for the run) and one repo read, made only when the host names no repo and the base has a queue."""
    try:
        if not getattr(host, "queue_rule", lambda: None)():
            return False
        return _m.repo_full_name(host).casefold() == _m.SETTINGS_REPO.casefold()
    except Exception:  # an unread queue or repo is no proof that the queue judges: the lint runs here
        return False

READY_CLOSE_QUEUED_LINE = "merge: this head closes a debt, and the merge queue run judges the close. No Retire test ran here."

READY_WAITING_REMEDY = "Fix it on the branch and push; nothing was changed by this run."

READY_WAITING_PASS_FMT = "merge: the ready checks pass on {sha}, and the draft run is not finished: not a ready pass."  # no parenthesis: READY_PASS_FMT and READY_PASS_SKIPPED_FMT both need `(checks)`, so no pattern of the ready-mark guard matches it

READY_BUSY_WAITING_FMT = "merge: {busy}, so the ready checks do not run here while the draft run is not finished. The `checks` run on GitHub covers them where the head has one; the rest run here, after the load brake's wait, when you run this again once the draft run ends."

READY_BUSY_UNFINISHED_FMT = ("merge: the `checks` run of the draft on {sha} is not finished and {busy}, so #{n} stays a draft and nothing was pushed. The run covers the ready rows on GitHub: "
                             "run this again when it ends (no CPU or memory wait, no tree and no ci-job run started here).")


def ready_checks_while_waiting(root, checks, n, info, base, default, host=None, load=None):
    """The ready checks of `checks` (all of merge.readyChecks) on the head of pull request `n`, run while its draft run is not finished, so a failure shows now and not after the wait. On the default base they run on the head as it is.
    They make no push, no ready mark and no lock. The verdict lines print as the ready pass prints them. -> [] when they pass, else the lines of the refusal they raised, for the caller to put before its own:
    a failing check never hides the unfinished run, and the unfinished run never hides a failing check. Another base reads the dry merge of the head into it (open_merge_worktree), as the ready pass does.
    A pass says READY_WAITING_PASS_FMT, never READY_PASS_FMT: the ready-mark guard reads that line as a ready pass for the head (guard_merge `_ready_stood_shas`), and a head whose draft run is not finished has none.
    The dry merge commit (another base) carries fixed dates (merge_dates), so a poll on the same head and main builds the same HEAD and ci-job's saved passes answer it (`PASS (cached)`).
    The verdict lines name the lane's head, never the merge commit (run_ready_checks `named`).
    No row runs while GitHub runs them. `load` (ready_load_word) with the word "ci" leaves them to the draft run, and the one line READY_BUSY_WAITING_FMT is the only output (no worktree, no wait, no read).
    On any other load, a `checks` run of the head that is not finished (draft_ready_read) does the same with one line that says so (no worktree and no wait). A head with no `checks` run, and a failed read, run the rows here.
    `host` (a repo with a draft run): on the default base, a row the `checks` run of the head already passed is read from it (draft_ready_read) and not run again, on any load.
    Cost: the ready pass's ready checks once (one ci-job run per job, one worktree), with no open-PR clash read and no debt-close lint. A poll that repeats a head and main reads each saved pass (`PASS (cached)`) and runs no check: the fetches and the worktree remain."""
    if load is not None and load.word == "ci":
        return [READY_BUSY_WAITING_FMT.format(busy=ready_busy_text(load))]
    read_covered, unfinished = draft_ready_read(host, info, checks) if host is not None else ({}, False)
    if unfinished:
        return ["merge: the `checks` run of the draft on GitHub is not finished, so no ready check runs here. Run this again when it ends: a row the run did not cover runs here then."]
    tmp = wt = None
    try:  # the open is inside the try: a conflict with the base is a line to print before the unfinished run's refusal, not a stop that hides it
        tmp, wt = _m.open_worktree(root, info, base) if default else open_merge_worktree(root, info, base)
        covered = read_covered if default and not _m.head_claim(wt) else {}  # a claim head stops the draft step, so no covered row is read
        run_ready_checks(wt, n, base, checks, remedy=READY_WAITING_REMEDY, body=info.get("body"), part="checks", named=info["head"], covered=covered, caller=root)  # `part` keeps the pass line unsaid; with no `pre` it changes nothing else
        _m.say(READY_WAITING_PASS_FMT.format(sha=info["head"][:9]))  # the lane's own head
    except _m.Stop as e:
        return [str(e)]
    finally:
        if wt:
            _m.drop_worktree(root, tmp, wt)
    return []

def lint_ran_ready_checks(root, host, n, info):
    """True when the repo owes the ready line (ready_line_owed) and the newest counted lane-lint comment on the live head info["head"] is a PASS.
    Where the line is owed and no lane-lint PASS names the head or carries to it (none or FAIL), it is a Stop with that one remedy, before any row runs: a draft lint runs no row, and a lint after the ready mark runs them all again.
    A head's lint comment with no readable Result prints that line, and every row runs here.
    A config or comment read that fails, or a failed read of a carried PASS, prints one line and reads False, so every row runs here.
    Cost: one config read; the comment list only where the line is owed, and one lint_verdict read where no PASS with the line names the head."""
    try:
        if not _m.ready_line_owed(root, info["base"], _m.DEFAULT_CONFIG, info["head"], info.get("branch")):
            return False
        bodies = _m.counted_lints(host.issue_comments(info.get("created") or "1970-01-01T00:00:00Z")[1].get(n, []),
                                  root, _m.DEFAULT_CONFIG, info["base"], info["head"], info.get("branch"))
        if _m.lint_state(bodies, info["head"]) == "pass":
            return True
        unread = []
        lint = _m.lint_verdict(host, n, info, root, _m.DEFAULT_CONFIG, unsaid_counts=True, unread=unread)
        if lint == "none" and unread:
            raise _m.Stop(f"a carried PASS was not read: {', '.join(sorted(set(unread)))} {_m.UNKNOWN_CITE}")
    except _m.Stop as e:
        _m.say(f"merge: whether a lane-lint PASS ran the ready checks of {info['head'][:9]} could not be read ({' '.join(str(e).split())[:200]}); each runs here.")
        return False
    if lint == "pass":
        return False
    told = (f"merge: #{n}: {_m.LINT_NOT_READY[lint][1]} ({info['head'][:9]}). Run `merge --lane-lint {n}` first, while #{n} is a draft: "
            "that lint runs no ready row, and one after the ready mark runs them all again.")
    if lint == "unknown":
        _m.say(told)
        return False
    raise _m.Stop(f"{told} #{n} stays a draft and nothing was pushed. {READY_CHECKS_CITE}")

def add_ready_line(root, host, n, info):
    """After every ready row passed on pull request `n`: where the repo owes the ready line (ready_line_owed), post the lane-lint PASS with that line for the live head,
    only when a lane-lint PASS names the head or carries to it (lint_verdict), so no line lands on a head that no lane lint read. With no such PASS, or a failed read, it posts
    nothing and names the lane lint. A head the join already counts gets no second comment. A post that fails is a Stop, so no ready mark follows it.
    Cost: one config read; where the line is owed, up to two lint_verdict reads and one comment."""
    head, linted = info["head"], []
    try:
        if not _m.ready_line_owed(root, info["base"], _m.DEFAULT_CONFIG, head, info.get("branch")):
            return
        if _m.lint_verdict(host, n, info, root, _m.DEFAULT_CONFIG) == "pass":
            return
        lint = _m.lint_verdict(host, n, info, root, _m.DEFAULT_CONFIG, linted=linted, unsaid_counts=True)
        why = None if lint == "pass" else f"{_m.LINT_NOT_READY[lint][1]} ({head[:9]})"
    except _m.Stop as e:
        why = f"whether a lane-lint PASS holds for {head[:9]} could not be read ({' '.join(str(e).split())[:200]})"
    if why:
        _m.say(f"merge: #{n}: {why}, so no comment says `{_m.LINT_READY_LINE}`. Run `merge --lane-lint {n}` before --confirm.")
        return
    body = _m.lint_body(n, head, ready=True, linted=linted[0] if linted else None)
    unposted = _m.post_lint(host, n, body, f"The join reads no PASS for {head[:9]} until it is, so #{n} stays a draft.", f"merge {n} --ready")
    if unposted:
        raise _m.Stop(f"{unposted[0]} {READY_CHECKS_CITE}" + "".join(f"\n{line}" for line in unposted[1:]))

STEP_CITE = "(decision stalled-steps, each pull request says done or what is left)"

STEP_FORMS = "`Step: <id> done: <check that proves it>`, `Step: <id> left <session, owner or trial>: <what remains>` or `Step: none: <why>`"

def refuse_step_lines(root, n, info):
    """Raises Stop when the `Step:` lines of the body of pull request `n` (info["body"], read by skills/roadmap/step_line.py) break a rule of the decision: no line or a
    malformed one, an id that names no step, `none` on a lane/ branch or where a step's `pr` is `n`, `done` on a step with an open part, or `done` on a step whose wait
    another pull request left, without `covers #N`. The steps are those on origin's record branch, fetched first. A repo with no such branch or no step file has no check.
    A roadmap that cannot be read prints one unknown line and refuses nothing.
    Cost: one fetch of the record branch and the two git starts of ruled_store.step_records; a `done` line on a step with `parts` also loads the roadmap build."""
    def unread(why):
        _m.say(f"merge: unknown roadmap steps ({why}), so the `Step:` lines of #{n} are not checked for this and nothing is refused.")

    ref, why = _m.ruled_store.store_ref(root)
    if why:
        return unread(why)
    c, out = _m.git(root, "fetch", "-q", "origin", _m.branch_refspec(ref.partition("/")[2]))
    if c:
        if "couldn't find remote ref" in out:  # no record branch: no roadmap
            return None
        return unread(f"git fetch of {ref} failed: {' '.join(out.split())[:200]}")
    steps, state, bad_files = _m.ruled_store.step_records(root)
    if state == "absent" or state == "ok" and not steps and not bad_files:
        return None
    if state != "ok":
        return unread(state)
    spec = _m.importlib.util.spec_from_file_location("step_line", _m.IDLE_BUILD.with_name("step_line.py"))
    step_line = _m.importlib.util.module_from_spec(spec)
    spec.loader.exec_module(step_line)
    lines, malformed = step_line.parse(info.get("body") or "")
    problems = [f"`{text}` has none of the three forms of a `Step:` line: {STEP_FORMS}." for text in malformed]
    if not lines and not malformed:
        problems.append(f"the body has no `Step:` line. Add one outside any code block or comment: {STEP_FORMS}.")
    left = {line["id"] for line in lines if line["kind"] == "left"}
    build = None
    for line in lines:
        sid = line["id"]
        if line["kind"] == "none":
            named = sorted(k for k, s in steps.items() if type(s.get("pr")) is int and s["pr"] == n)
            if named or info["branch"].startswith("lane/"):
                told = f"the `pr` field of step {', '.join(named)} names #{n}" if named else f"{info['branch']} is a lane branch"
                problems.append(f"`Step: none` is refused: {told}. Write a `done` or `left` line for the step; where the roadmap has none, ask triage to file one.")
            continue
        if f"{sid}.json" in bad_files:
            unread(f"the step file {sid}.json is no JSON object")
            continue
        if sid not in steps:
            problems.append(f"`Step: {sid}` names no step on {ref}. Write the id of a step; where the roadmap has none, ask triage to file one.")
            continue
        if line["kind"] != "done" or sid in left:  # a `left` line for the step beats its `done` line, as the close reads them
            continue
        step = steps[sid]
        wait = step.get("wait")
        by = wait.get("pr") if isinstance(wait, dict) else None
        if type(by) is int and by not in (n, line["covers"]):
            problems.append(f"`Step: {sid} done`: step {sid} waits on what #{by} left. End the line with `covers #{by}` if this pull request finishes it, else write a `left` line.")
        if isinstance(step.get("parts"), list):
            try:
                build = build or _m.load_roadmap_build()  # parts_done's one home
            except Exception as error:
                unread(f"the roadmap build did not load: {type(error).__name__}: {error}")
                continue
            if not build.parts_done(steps, step):
                problems.append(f"`Step: {sid} done`: step {sid} has a part that is not done. Write a `left` line for it, or a line for the part this pull request finishes.")
    if problems:
        raise _m.Stop("\n".join([f"the `Step:` lines of #{n} are refused {STEP_CITE}:", *problems,
                                f"#{n} stays a draft and nothing was pushed. Edit the pull request body (no push), then run this again."]))
    return None

def draft_step(root, cfg, n, host, info, merge_main=False):
    """`merge <pr> --confirm` on a draft: run the gates, then mark the pull request ready. It pushes nothing, so the branch is final at ready (decision records-index-at-merge: CI writes the records page).
    merge_main (only `merge <pr> --ready` passes it): the step merges main into no head. A head that lacks the tip but merges cleanly with it keeps its head and the green draft run stands. A conflict stops, as holds_base reads it.
    On the default base, a conflict (holds_base) or a Record-claim head stops the step. On another base the step never reads the claim, and marks the pull request ready once any readyChecks pass on the dry merge of the head into the base; a conflict stops it there only when readyChecks are declared (open_merge_worktree). A failed check leaves the pull request a draft.
    Order of the gates: the head's checks (head_state: red or unread stops), the head's config (head_config_refusal), the body's `Step:` lines (refuse_step_lines), then draft_run_verdict, which must read pass for the head as the PR holds it. An unknown run on a head that holds no draft workflow counts as a pass; any other state stops and the pull request stays a draft.
    Takes no lock, claims no number and merges no pull request: a claim stays at the ready confirm.
    A repo that declares merge.readyChecks also runs them first, before the ready mark, on every path (the ready checks, decision lanes-run-no-full-ci-job). One ci-job run per job, and a second for a job that lists a suite check, in one worktree; the no-suite checks run first.
    A debt close is linted here (debt_check), except on the default base when the merge queue run judges it (queue_judges_close): then no Retire test runs here, and a head that closes a debt prints READY_CLOSE_QUEUED_LINE.
    There, a close that owes a cite the PR body lacks (lint owed_cites) refuses before the ready rows. A read that cannot run prints one line and refuses nothing.
    On the default base, the head does not run again a row the draft run of `checks.yml` already ran on GitHub (draft_ready_read, run_ready_checks `covered`); a row it did not run or could not read runs here.
    A `checks` run of the head that is not finished refuses the step at once, on any load and any base, before any tree, CPU wait or ci-job run: GitHub runs the ready rows then, and the run cannot see this host's load, so this side stands down.
    A head with no `checks` run, and a failed read, run the rows here. With the run finished, only the rows it did not cover run here, after the CPU wait.
    The load brake's word (ready_load_word, caller `ready-rows`, one read by this helper per run; the CPU wait reads again) picks the text of the refusal: over the limit ("ci") it is READY_BUSY_UNFINISHED_FMT, else it names no load. Over the limit, a draft run (lane-touched-tests) that is not finished runs no ready row either (ready_checks_while_waiting).
    Under requiredChecks "none", a head whose lane-lint PASS says the ready checks ran (lint_ran_ready_checks) runs only the DRAFT_READY_NOT_READ rows here, on any base.
    After every row passes, and before the claim stop and the ready mark, add_ready_line posts the lane-lint PASS line where the repo owes it.
    The records row is covered by the body-edit run's status when its hash is the body held now (records_body_covered), else it runs here."""
    base = info["base"]
    # A head that will not merge never goes ready; before any push. Under "first-proof" CI is live, so the read is made as a confirm makes it (needs_proof), and an
    # unread head is refused as well as a red one. Under "none" head_state reads nothing and is green.
    state = (host.head_state(n, info["head"], needs_proof=True) if _m.needs_head_proof(cfg.get("merge", {}).get("requiredChecks"))
             else host.head_state(n, info["head"]))
    red = _m.head_check_red(state, draft=True)  # a draft skips its heavy jobs, and a workflow whose every run skipped is the draft, no red here
    if red:
        raise _m.Stop(f"the head of #{n} has a red check, so it stays a draft and nothing was pushed {_m.GREEN_CITE}: {red}.")
    if state.startswith("unknown"):
        raise _m.Stop(f"the head of #{n} could not be read, so it stays a draft and nothing was pushed {_m.GREEN_CITE}: {state}.")
    refused = _m.head_config_refusal(root, info["head"], base)
    if refused:
        raise _m.Stop(f"{refused} #{n} stays a draft and nothing was pushed. {_m.HEAD_CONFIG_CITE}")
    refuse_step_lines(root, n, info)  # a body edit fixes it, so it reads before the draft run and the ready rows are waited on
    # The draft run's test legs (Windows, macOS, Linux) must have passed on the lane's own head.
    draft, draft_lines = draft_run_verdict(root, host, info, base, info["head"], exempt=lambda value: value == "none")
    # A failed or unfinished run is a run on the head. No run at all is owed only where the head holds the draft workflow: a repo without it has no draft run to wait for.
    if draft == "unknown" and not head_has_draft_workflow(root, info["head"]):
        draft = "pass"
    checks = cfg.get("merge", {}).get("readyChecks")
    load = ready_load_word() if checks else None  # the helper's one read of the run (the CPU wait reads again)
    if draft != "pass":
        word = {"fail": "failed", "wait": "not finished"}.get(draft, "unknown")
        remedy = {"fail": "Fix the failed job and push, then run again.", "wait": "Wait for the run to finish, then run again."}.get(
            draft, "If no `touched` job has run on this head, push a commit, or convert the pull request to a draft again, to start the draft run; then run again.")
        # The run takes long: the ready checks cost little, and a failure of theirs is worth showing now, before the refusal.
        shown = ready_checks_while_waiting(root, checks, n, info, base, base == cfg["defaultBranch"], host=host, load=load) if draft == "wait" and checks else []
        raise _m.Stop("\n".join([*shown, f"the draft run of lane-touched-tests on {info['head'][:9]} is {word}, not a pass, so #{n} stays a draft and nothing was pushed {DRAFT_CITE}:",
                              *draft_lines, remedy]))
    if not checks:
        _m.say(READY_NO_CHECKS_LINE)
    default = base == cfg["defaultBranch"]
    read_rows = None  # (covered, unfinished) of the `checks` run, read before any tree; the ready rows below reuse it
    covered_by = {}  # run_ready_checks' `covered` and `source` on the calls that take no draft run's rows, when a lane-lint PASS covers them
    if checks:
        if lint_ran_ready_checks(root, host, n, info):
            read_rows = {c: ("pass", "") for c in checks if bare_row(c) not in DRAFT_READY_NOT_READ}, False
            covered_by = {"covered": read_rows[0], "source": f"covered by the lane-lint PASS on {info['head'][:9]} (run or skipped by scope before it)"}
        else:
            read_rows = draft_ready_read(host, info, checks)
        if read_rows[1]:  # an unfinished run refuses at once: the lane is free, and no poll reads GitHub again. A head with no `checks` run at all is not this: its rows run here
            text = (READY_BUSY_UNFINISHED_FMT.format(sha=info["head"][:9], busy=ready_busy_text(load), n=n) if load.word == "ci" else  # an unread load has no number for ready_busy_text
                    f"merge: the `checks` run of the draft on {info['head'][:9]} is not finished on GitHub, so #{n} stays a draft and nothing was pushed. Run this again when it ends: "
                    "a ready row the run did not cover runs here then (no tree and no ci-job run started here).")
            raise _m.Stop(f"{text} {READY_CHECKS_CITE}")
    if not default:
        _m.say(f"merge: {base} is not the default branch ({cfg['defaultBranch']}). Nothing was pushed.")
        if not checks:
            _m.say(READY_UNCHECKED_FMT.format(n=n, sha=info["head"][:9]))
    if default or checks:  # one worktree, one open_worktree call, on either base
        tmp, wt = _m.open_worktree(root, info, base) if default else open_merge_worktree(root, info, base, announce=True)  # another base: the ci-job steps read the merge, a head behind it included; the debt-close lint and the clash read info["head"]
        try:
            pre = (root, host, info)
            if not default:
                run_ready_checks(wt, n, base, checks, pre=pre, **covered_by)
                add_ready_line(root, host, n, info)
            else:
                claim = _m.head_claim(wt)
                if claim:
                    if checks:
                        run_ready_checks(wt, n, base, checks, pre=pre, **covered_by)  # before the remedy: it has the session mark ready by hand, past the checks
                        add_ready_line(root, host, n, info)
                    raise _m.Stop(READY_CLAIM_STOP_FMT.format(sha=info["head"][:9], branch=info["branch"], claim=claim) + " "
                               f"Mark #{n} ready by hand ({_m.READY_ROUTES}), then run --confirm again. Nothing was pushed. {_m.RECORDS_CITE}")
                stale, stands = _m.holds_base(wt, f"origin/{base}", info["head"])
                if stale:  # holds_base ends with the remedy
                    raise _m.Stop(("BEHIND: " if "does not hold" in stale else "UNKNOWN: ") + stale + " Nothing was pushed.")
                if stands:
                    if merge_main:  # only `--ready`: the head is kept as it is, since the green draft run stands on it
                        _m.say(f"merge: {stands}. The green draft run stands. The head is kept: {base} is not merged into {info['branch']}.")
                    else:
                        _m.say(f"merge: {stands}. The green run stands.")
                if checks:
                    covered = read_rows[0]
                    queued = queue_judges_close(host)
                    owed = unread = None
                    if queued:  # read before the ready rows: a cite the queue run would miss is refused here, not after its wait
                        try:
                            debt = _m.load_debt_retire()
                        except ImportError as e:
                            unread = e
                        else:
                            try:
                                owed = debt.owed_cites(wt, f"origin/{base}", info["head"], info.get("body") or "")
                            except (debt.Unknown, OSError, _m.subprocess.SubprocessError) as e:
                                unread = e
                        if unread:
                            _m.say(f"merge: unknown whether this head closes a debt that owes a cite ({' '.join(str(unread).split())[:200]}); the merge queue run judges it.")
                        if owed:
                            raise _m.Stop("\n".join([*owed, f"#{n} stays a draft and nothing was pushed. Edit the PR body, then run this again. {_m.DEBT_CITE}"]))
                    passed = run_ready_checks(wt, n, base, checks, pre=pre, covered=covered, part="checks" if queued else None, **({"source": covered_by["source"]} if covered_by else {}))  # the ci-job steps read the head's tree in wt; the debt-close lint (its diff and each Retire test's scratch worktree) and the open-PR clash read the head in info
                    if queued:
                        _m.say(passed)
                        if owed is not None:
                            _m.say(READY_CLOSE_QUEUED_LINE)
                    add_ready_line(root, host, n, info)
                else:
                    _m.say(READY_UNCHECKED_FMT.format(n=n, sha=info["head"][:9]))  # the one line that names the head for the ready-mark guard
        finally:
            _m.drop_worktree(root, tmp, wt)
    close_replaced(host, n, info)  # after the checks, so a red or refused step closes nothing; before the ready mark, which may stay unmarked
    _m.say(READY_HEAD_FMT.format(n=n, sha=info["head"][:9], branch=info["branch"]))
    host.passed_head = info["head"]  # the head the checks above ran on; a later read may have replaced the run's first one
    ok, why = host.ready(n)
    if ok:
        _m.say(f"merge: #{n} is ready now. No pull request was merged. When its run is green, run --confirm again to merge.")
    else:
        _m.say(f"merge: #{n} stays a draft ({' '.join(why.split()) or 'no reason given'}). Once it is marked ready and its run is green, run --confirm again to merge. No pull request was merged.")
    _m.sync_type_labels(host, n, info)  # last: its writes clear the GET memo
    return 0
