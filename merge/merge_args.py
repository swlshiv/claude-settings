"""The argument family of the merge tool (decision merge-split-by-family): the command line's parser and the types of its arguments.

merge/merge.py loads this file at its end, by path, as a new module for each copy of merge.py (`load_family`), so two copies of merge.py hold two copies of this code. It keeps each name here: `name = _ag.name`.
Each name that merge.py binds is read here as `_m.<name>` and never imported. `_m` is a view of that copy's own globals, set before this file runs. A patch of merge.<name> then reaches this code, and no copy reads another's names.
A name defined here is called here by its own name, so a test patches it as merge._ag.<name>; merge.py's own callers read the rebound merge.<name>.
This file never imports merge: under the guard the merge module is named merge_tool, so that import would load a second copy.
"""
_m = globals()["_m"]  # set by merge.py's load_family before this file runs; read as a global so that a static check sees it bound

RELEASE_LINT_VERDICTS = ("PASS", "FAIL", "UNKNOWN-AT-CAP")  # the verdicts of `bin/ci-job checks --lint` a lane reports

def iso_time(text):
    """-> the aware datetime of a UTC time `YYYY-MM-DDTHH:MM:SSZ`, or None when `text` is not one (a timestamp the read did not give is None too)."""
    try:
        return _m.datetime.datetime.fromisoformat(text[:-1] + "+00:00") if text and text.endswith("Z") else None
    except ValueError:
        return None

def iso_arg(text):
    """argparse type of --since and --split: a UTC time `YYYY-MM-DDTHH:MM:SSZ`, kept as the text."""
    if not _m.re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", text, _m.re.ASCII) or iso_time(text) is None:
        raise _m.argparse.ArgumentTypeError(f"{text!r} is not a UTC time like 2026-11-14T00:00:00Z")
    return text

def since_arg(text):
    """The form of `--status --since`: iso_arg's UTC time, or a bare date `YYYY-MM-DD`, kept as that day's `T00:00:00Z`. `--review-tally --since` keeps iso_arg alone."""
    return iso_arg(text + "T00:00:00Z" if _m.re.fullmatch(r"\d{4}-\d\d-\d\d", text, _m.re.ASCII) else text)

def pr_arg(text):
    """argparse type of a pull request number (--release-check, --blame): digits only."""
    if not text.isdigit():
        raise _m.argparse.ArgumentTypeError(f"{text!r} is not a pull request number")
    return int(text)

def lint_arg(text):
    """argparse type of --lint: N@SHA:VERDICT -> (N, SHA, VERDICT). SHA is the full lowercase 40-hex head the lint ran on, and the verdict is one of
    RELEASE_LINT_VERDICTS exactly. A verdict bound to no head is refused."""
    m = _m.re.fullmatch(rf"(\d+)@({_m.REVIEW_SHA}):({'|'.join(RELEASE_LINT_VERDICTS)})", text, _m.re.ASCII)
    if not m:
        raise _m.argparse.ArgumentTypeError(f"{text!r} is not N@SHA:VERDICT, with SHA a full lowercase 40-hex commit sha (the head the lint ran on) and VERDICT one of {', '.join(RELEASE_LINT_VERDICTS)}")
    return int(m.group(1)), m.group(2), m.group(3)

def main_run_arg(text):
    """argparse type of --main-run: a commit sha, 7 to 40 lowercase hex characters (a run's head_sha starts with it)."""
    if not _m.re.fullmatch(r"[0-9a-f]{7,40}", text, _m.re.ASCII):
        raise _m.argparse.ArgumentTypeError(f"{text!r} is not a commit sha of 7 to 40 lowercase hex characters")
    return text

def head_arg(text):
    """argparse type of --head: a full lowercase 40-hex sha, the one the review read."""
    if not _m.re.fullmatch(_m.REVIEW_SHA, text, _m.re.ASCII):
        raise _m.argparse.ArgumentTypeError(f"{text!r} is not a full 40-hex commit sha")
    return text

def round_arg(text):
    """argparse type of --round N:ROLE:MODEL:VERDICT -> (N, role, model, verdict)."""
    m = _m.re.fullmatch(rf"(\d+):({'|'.join(_m.REVIEW_ROLES)}):({_m.REVIEW_MODEL}):({'|'.join(_m.REVIEW_VERDICTS)})", text, _m.re.ASCII)
    if not m:
        raise _m.argparse.ArgumentTypeError(f"{text!r} is not N:ROLE:MODEL:VERDICT, with ROLE {'|'.join(_m.REVIEW_ROLES)} and VERDICT {'|'.join(_m.REVIEW_VERDICTS)}")
    return (int(m.group(1)), *m.group(2, 3, 4))

def grant_arg(text):
    """argparse type of --grant TEXT -> the text, when grant_pr accepts it."""
    if not _m.grant_pr(text):
        raise _m.argparse.ArgumentTypeError(f"{text!r} is not `#PR, item N x, owner, YYYY-MM-DD HH:MM CST|CDT`, with x one lowercase letter, or `#PR, own-PR-letters`, a ruling of that pull request")
    return text

def fix_verifier_arg(text):
    """argparse type of --fix-check REVIEWED_HEAD:reviewer:MODEL:PASS|FAIL -> (head, role, model, verdict)."""
    m = _m.re.fullmatch(rf"({_m.REVIEW_SHA}):({_m.REVIEW_ROLES[0]}):({_m.REVIEW_MODEL}):({'|'.join(_m.REVIEW_FIX_VERDICTS)})", text, _m.re.ASCII)
    if not m:
        raise _m.argparse.ArgumentTypeError(f"{text!r} is not REVIEWED_HEAD:{_m.REVIEW_ROLES[0]}:MODEL:VERDICT, with a full 40-hex head and VERDICT {'|'.join(_m.REVIEW_FIX_VERDICTS)}")
    return m.group(1, 2, 3, 4)

def build_parser():
    """The one home of merge's command line. The guard (hooks/guard_merge.py) parses a command with this, so its reading of -C and --repo-dir is the tool's own.
    Its long options are the names in MERGE_OPTIONS (hooks/merge_options.py), which the guard reads to name an argparse prefix; a test compares the two.
    allow_abbrev is off: a prefix such as `--repo` or `--confir` is an error, never the flag it starts."""
    p = _m.argparse.ArgumentParser(prog="merge", description=_m.USAGE.split("\n\n")[0], allow_abbrev=False)
    p.add_argument("pr", nargs="?", help="a pull request number; with --lane-lint, a number or a commit or ref")
    p.add_argument("-C", "--repo-dir", default=None, metavar="PATH", help="act in the checkout at PATH, not the one the process stands in; the last value wins")
    p.add_argument("--confirm", action="store_true")
    p.add_argument("--express", action="store_true", help="with --confirm: merge a prose-only PR whose body names a ruling in origin/roadmap's store; any other PR refuses")
    p.add_argument("--lane-lint", action="store_true", help="lint the head of a lane (PR number, commit or ref); takes no lock, merges no pull request; a PR on main behind main's tip is linted as the merge of its head and the tip, which is not pushed; a pass on a PR number posts one comment")
    p.add_argument("--base", default="", metavar="BRANCH", help="with --lane-lint on a commit or ref: the base branch to lint against (default main)")
    p.add_argument("--lint-unknown-ok", default="", metavar="REASON", help="with --lane-lint: go on when a lint step is unknown (never when one FAILs); logged")
    p.add_argument("--with", dest="with_prs", default=None, metavar="PR,PR,...", help="with --lane-lint on a PR number: also check the head against each named open PR (a comma list), even one of another session")
    p.add_argument("--touched-tests", action="store_true", help="with --lane-lint: after the lint passes, run the test files the diff touches in the lint worktree; HEAVY and needs-setup tests skip; a failing test refuses; a hung test (no output and no CPU, or only repeated lines, for 600 s) is unknown and no --lint-unknown-ok reason lifts it, and a test whose path names `mutate` runs with no hang stop; merge sets no time limit")
    p.add_argument("--role", metavar="TIER", help="cloud only: record this session's lane merge role (lane, with --step); a standing session's role is its hat lease")  # glossary-ok: existing name
    p.add_argument("--step", metavar="SLUG", help="with --role lane: the slug of this session's step, proved by its lane branch; the lane's confirm runs only on a pull request whose head is that step's lane branch")
    p.add_argument("--ready", action="store_true", help="mark a lane's draft pull request ready (after its review, and again after any return to draft): on the default branch the records step and the repo's ready checks, then close each open pull request the body names as replaced, then the host's mark; a ready pull request is left as it is; merges no pull request, takes no lock")
    p.add_argument("--fast-checks", action="store_true", help="the pre-ready run on a dry merge of the pull request onto its base, read-only: one pass, fail or unknown line per check; takes no lock, pushes nothing, marks nothing ready, posts nothing")
    p.add_argument("--take-out", action="store_true", help="take this session's own pull request out of the base's merge queue, under the merge lock; refused for an entry that is being built and for a batch integration PR; merges nothing")
    p.add_argument("--unlock", nargs="?", const=True, metavar="BRANCH")
    p.add_argument("--undo-check-unknown-ok", default="", metavar="REASON", help="go on when the silent-undo check cannot read the history; logged")
    p.add_argument("--base-red-ok", default="", metavar="REASON", help="go on when the base's latest run is red or unreadable (this merge carries the fix); logged")
    p.add_argument("--session", default="", metavar="NAME", help="your session name; the lock shows it to waiting runs")
    p.add_argument("--config", default=_m.DEFAULT_CONFIG)
    p.add_argument("--idle-lanes", action="store_true", help="list the lanes to archive from the roadmap's live file; takes no lock, merges and posts nothing")
    p.add_argument("--draft-idle", action="store_true", help="return to draft each open non-draft pull request whose head is red and whose newest pull_request run is 2 hours old or more (owner, 2026-11-23 10:54 CST), with one comment that says why and how to return; the janitor's daily job runs it; takes no lock, merges nothing")
    p.add_argument("--live", default=None, metavar="FILE", help="the publisher's live-work file: with --idle-lanes its lanes to archive, with --reviewed the lost-work rows")
    p.add_argument("--reviewed", action="store_true", help="list the open pull requests with their review record state and live CI")
    p.add_argument("--json", action="store_true", help="with --reviewed: print {readAt, rows} as one JSON object, a row for each open pull request with its number, next act, owner, ageHours, red and blockedOn, in place of the lines")
    p.add_argument("--ledger", action="store_true", help="with --reviewed --live FILE and --verdicts FILE: write the lost-work ledger (one JSON row per lost-work pull request and per pushed branch with no pull request) to --out, or print it, then the line `unsorted: N`")
    p.add_argument("--out", default=None, metavar="FILE", help="with --ledger: write the ledger here (nothing is written when a read stopped)")
    p.add_argument("--verdicts", default=None, metavar="FILE", help="with --ledger: the verdicts file, a tab-separated header row PR, verdict, kind, step, head, reason, then one row per sorted pull request")
    p.add_argument("--subsumed", default=None, metavar="FILE", help="with --ledger: optional, lines of `PR step group record age_h n=<count> subsumed_by=<list>`; fills each row's subsumed_by")
    p.add_argument("--review-tally", action="store_true", help="count review outcomes (rounds per model, how the round 1 FAILs went, unknown records) from one read of the review records since --since; takes no lock, writes nothing")
    p.add_argument("--since", type=str, default=None, metavar="ISO", help="with --review-tally: read the issue comments updated from this UTC time, YYYY-MM-DDTHH:MM:SSZ. With --status: the date floor of the sweep, that time or a day YYYY-MM-DD (default STATUS_SINCE)")
    p.add_argument("--split", type=iso_arg, default=None, metavar="ISO", help="with --review-tally: tally the pull requests whose starting record was posted before this time apart from those after it")
    p.add_argument("--audit-prs", action="store_true", help="one line per open pull request (head, draft, review verdict, lint state) from two bulk reads, then the gh calls of each route; takes no lock, writes nothing (but with --labels --status --write, which writes labels)")
    p.add_argument("--labels", action="store_true", help="with --audit-prs: a dry run of the type labels, one line per pull request in any state with the types of its diff (and, for a closed unmerged one, replaced or no ruling); GitHub GETs only; the git fetches write refs and objects in the clone, not the work tree. With --status: the status labels instead")
    p.add_argument("--status", action="store_true", help="with --audit-prs --labels: a dry run of the status labels (status:wrapped, status:superseded, status:dead-end, status:unknown), one line per pull request inside the date floor (--since); GETs only, and no label write unless --write")
    p.add_argument("--write", action="store_true", help="with --status: apply each row's label change (one POST for the labels it gains, one DELETE for each it loses; none when nothing differs); never closes a pull request; refused while STATUS_WRITE_OPEN is False (owner question 37, answered 08:52 CST Dec 2, keeps it False)")
    p.add_argument("--root", action="append", default=[], metavar="DIR", help="with --reviewed: a repo checkout to list, in place of the working directory's; repeat it for each repo")
    p.add_argument("--release-check", nargs="+", action="extend", type=pr_arg, metavar="N", help="one line per pull request: PASS, or FAIL and the reasons (open, review record done at the live head and unedited, lint verdict, clean merge, stack); a missing line is a FAIL; takes no lock, merges nothing")
    p.add_argument("--lint", action="append", type=lint_arg, default=[], metavar="N@SHA:VERDICT", help="with --release-check: the lint verdict of pull request N on head SHA (full lowercase 40-hex; PASS, FAIL or UNKNOWN-AT-CAP); a SHA that is not the live head FAILs, and a number with none FAILs")
    p.add_argument("--review-record", action="store_true", help="print the review record for the pull request's live head (posts nothing without --post)")
    p.add_argument("--post", action="store_true", help="post the printed review log as a PR comment by REST (needs --review-record); a log the newest one already matches is not posted again")
    p.add_argument("--head", type=head_arg, metavar="SHA", help="with --review-record: the 40-hex head the review read; the live head must equal it. With --confirm: the 40-hex head a relayed yes named; a moved head is refused before anything is claimed")
    p.add_argument("--kind", choices=("docs-only",), help="with --review-record: docs-only for a change whose every file is a doc, which owes no round; omit it for any other change")
    p.add_argument("--round", action="append", type=round_arg, default=[], metavar="N:ROLE:MODEL:VERDICT", help="with --review-record: one reviewer line; repeat it")
    p.add_argument("--fix-check", type=fix_verifier_arg, metavar="HEAD:reviewer:MODEL:VERDICT", help="with --review-record: the `Fix check:` line, after the rounds; HEAD is the reviewed head the fix diff starts from; the review log that names HEAD (the newest, or an older one under older_start_record's guards) has no Fix check line or a PASS one; after a PASS one, a head that is a merge must have a second parent on the base or heading another open pull request, or two parents that both descend from that Head, with no edit beyond git's own merge")
    p.add_argument("--grant", type=grant_arg, metavar="TEXT", help="with --review-record: the owner's grant of round 4, `#PR, item N x, owner, YYYY-MM-DD HH:MM CST|CDT`, with PR the pull request's own number; the rounds must then reach round 4")
    p.add_argument("--net-value", choices=_m.REVIEW_NETS, default="not owed", help="with --review-record: the net value of a change after the final round (round 3, or 4 with --grant) when that round failed; a passing round, or a passing fix verifier after any round, owes none")
    p.add_argument("--touches", action="store_true", help="list the open pull requests that touch a failing case or a named file; takes no lock, merges and posts nothing")
    p.add_argument("--run", default=None, metavar="RUN", help="a workflow run, by its id or its Actions run URL. With --touches: the run whose failing log lines name the cases")
    p.add_argument("--main-run", type=main_run_arg, default=None, metavar="SHA", help="judge the push run of commit SHA on main against the push run before it and print one line, `main run <sha9>: <outcome>. <detail>`; stands alone; takes no lock, merges and writes nothing")
    p.add_argument("--case", action="append", default=[], metavar="TEXT", help="with --touches: a case to find in the `+` lines of an open pull request's patch; repeat it")
    p.add_argument("--file", action="append", default=[], metavar="PATH", help="with --touches: a file an open pull request changes; repeat it")
    return p
