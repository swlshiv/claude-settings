# section 43884
FAMILY = "run-cancel"
from _nowindow import HANG_SECONDS_DEFAULT  # noqa: E402  the one hang definition (hooks/_nowindow.py), read here and never copied
sys.path.insert(0, os.path.join(REPO, "tests"))
import lift_line  # noqa: E402  the one reader of a context line on stdout (tests/lift_line.py)
# `run-cancel`. A cancel of a CI run is refused while the run's jobs show it moving. Three Bash forms reach it (`gh run cancel <id>`,
# `gh api -X POST repos/o/r/actions/runs/<id>/cancel`, and the `force-cancel` form), and so does the MCP call
# mcp__github__actions_run_trigger with method cancel_workflow_run. The guard makes one REST read, the run's jobs
# (`actions/runs/<id>/jobs`). Each job carries its steps in that same response, so one read decides.
#
# REFUSED: every job is completed (nothing to cancel); a job in progress whose step finished within HANG_SECONDS_DEFAULT (the
# run is moving: incident 1 cancelled duo-ui 37 s after its flat-pass step finished, 24 s into its next step); a run on the default
# branch. Every form in RUNC_BASH is refused, which covers a gh api cancel whose options before the route take a value (-H, --jq,
# -q, -t, -f, -F, --input), a backslash line break before the route, and a -f or -F field with no -X (an implicit POST). The refusal
# of a moving run names the window as time since a step finished, and never says the run counts as hung.
# ALLOWED: a job in progress whose last step finished 2 h before the cancel; a failed jobs read (rests on owner question 95,
# the recommended default); quoted and heredoc text that only mentions the command; a run view, rerun, list, watch, and a GET of
# the cancel route, each with no read of the run. UNGUARDED GAP (allowed, pinned): a cancel in the middle of a long step whose
# last step ended past the window passes, because the rule reads the last step end, not the step's age.
#
# THE WINDOW. HANG_SECONDS_DEFAULT is the one hang definition (hooks/_nowindow.py). The window's use here is a pick that decision
# run-cancel records, made after a refuter consult (question 95). The premise check below stops the run if a case's age sits on the
# wrong side of it.
#
# THE CLOCK. Every case runs with LOCAL_TIME_NOW set to RUNC_NOW, the instant the cancel lands, so the guard's "now" is the
# hook clock (local_time.clock) and no verdict reads the real time. The steps are cut from RUNC_NOW: 37 s and 24 s before it for
# incident 1, 2 h before it for the allowed cases. GH_REPO is unset for every case, so a repo is named only by the command itself.
#
# THE FIXTURES. One make_fake_gh stand-in per jobs state (its `jobs=` option, section 442). RUNC_COUNT is the call log: one line
# per gh call of a fake that names it, holding that call's argv. The cost pin, the repo check and the zero-read controls read it.
# RUNC_BROKEN answers every call with text that is not JSON.
#
# NAMES. The helpers take the RUNC_ and _runc_ prefixes: RC_ is taken by the red-run commit section (s43410).

RUNC_RULE = "run-cancel"
RUNC_RUN = 98765                                   # the run every case cancels
RUNC_NOW = "2026-12-04T06:49:42+00:00"             # the cancel's instant: incident 1's cancel landed at 06:49:42Z
RUNC_ENV = {"LOCAL_TIME_NOW": RUNC_NOW, "GH_REPO": None}  # the hook clock; None unsets the runner's own GH_REPO for every case
RUNC_MCP = "mcp__github__actions_run_trigger"
RUNC_MCP_INPUT = {"method": "cancel_workflow_run", "owner": "y", "repo": "x", "run_id": RUNC_RUN}
RUNC_DIR = os.path.join(ROOT, "run-cancel")
RUNC_COUNT = os.path.join(RUNC_DIR, "gh-calls.log")          # the call log: one line per gh call of a fake that names it, its argv as JSON
RUNC_FLIGHT = os.path.join(RUNC_DIR, "gh-in-flight")          # incident 1: duo-ui in progress, a step ended 37 s before the cancel
RUNC_DONE = os.path.join(RUNC_DIR, "gh-all-done")             # every job completed, 2 h before the cancel
RUNC_DEFAULT = os.path.join(RUNC_DIR, "gh-default-branch")    # a job in progress, its last step ended 2 h before, on main
RUNC_OLD = os.path.join(RUNC_DIR, "gh-step-old")              # the same job on a feature branch: the allowed control
RUNC_BROKEN = os.path.join(RUNC_DIR, "gh-broken")             # the jobs read answers text that is not JSON
RUNC_GAP = os.path.join(RUNC_DIR, "gh-unguarded-gap")         # a long step in progress, its last step ended 2 h before: the Unguarded gap
RUNC_SLOW = os.path.join(os.path.dirname(RUNC_GAP), "gh-slow")  # the moving run of RUNC_FLIGHT, answered after 12 s
RUNC_OWNER_Q = "rests on owner question 95"
RUNC_JOBS = "actions/runs/%d/jobs" % RUNC_RUN
RUNC_REPO_JOBS = "repos/y/x/" + RUNC_JOBS                     # the route a cancel of y/x's run reads: the named repo, not the folder's

# GitHub's times. 06:49:42Z is the cancel; 04:49:42Z is 2 h before it.
RUNC_T_FLAT_END = "2026-12-04T06:49:05Z"      # the flat-pass step ended 37 s before the cancel
RUNC_T_NEXT_START = "2026-12-04T06:49:18Z"    # the next step began 24 s before the cancel
RUNC_T_2H = "2026-12-04T04:49:42Z"            # 2 h before the cancel
RUNC_T_2H_NEXT = "2026-12-04T04:49:50Z"       # the next step began 8 s after that finish

# THE PREMISE CHECK. The ages the cases name sit clear of the window: the 37 s and 24 s steps inside it, the 2 h steps past it.
# A window that moved across one of them would make the cases test the wrong side, so the run stops before any case.
RUNC_AGES_INSIDE_S = (37, 24)
RUNC_AGE_PAST_S = 2 * 60 * 60
if not all(age < HANG_SECONDS_DEFAULT for age in RUNC_AGES_INSIDE_S) or RUNC_AGE_PAST_S <= HANG_SECONDS_DEFAULT:
    sys.exit("fixture setup failed: the run-cancel ages sit on the wrong side of HANG_SECONDS_DEFAULT (%s s) in hooks/_nowindow.py"
             % HANG_SECONDS_DEFAULT)

# (command, label) for each Bash form. Each is one cancel; the label names it in a case's name. The options that take a value sit
# before the route, as a session writes them. The -f and -F forms with no -X are an implicit POST, which gh sends.
RUNC_BASH = (("gh run cancel %d" % RUNC_RUN, "gh run cancel"),
             ("gh api -X POST repos/y/x/actions/runs/%d/cancel" % RUNC_RUN, "gh api cancel"),
             ("gh api -X POST repos/y/x/actions/runs/%d/force-cancel" % RUNC_RUN, "gh api force-cancel"),
             ("gh api --method POST -H \"Accept: application/vnd.github+json\" /repos/y/x/actions/runs/%d/cancel" % RUNC_RUN,
              "gh api -H before the route"),
             ("gh api -X POST --jq .id repos/y/x/actions/runs/%d/cancel" % RUNC_RUN, "gh api --jq before the route"),
             ("gh api -X POST -q .id repos/y/x/actions/runs/%d/cancel" % RUNC_RUN, "gh api -q before the route"),
             ("gh api -X POST -t \"{{.id}}\" repos/y/x/actions/runs/%d/cancel" % RUNC_RUN, "gh api -t before the route"),
             ("gh api -X POST -f note=stuck repos/y/x/actions/runs/%d/cancel" % RUNC_RUN, "gh api -f before the route"),
             ("gh api -X POST --input body.json repos/y/x/actions/runs/%d/cancel" % RUNC_RUN, "gh api --input before the route"),
             ("gh api -X POST \\\n  -H \"Accept: application/vnd.github+json\" \\\n  repos/y/x/actions/runs/%d/cancel" % RUNC_RUN,
              "gh api with backslash line breaks"),
             ("gh api repos/y/x/actions/runs/%d/cancel -f note=stuck" % RUNC_RUN, "gh api -f with no -X, an implicit POST"),
             ("gh api repos/y/x/actions/runs/%d/cancel -F note=stuck" % RUNC_RUN, "gh api -F with no -X, an implicit POST"))


def _runc_step(number, name, status, conclusion, started, completed):
    """One step of a job, as GitHub's jobs read sends it."""
    return {"number": number, "name": name, "status": status, "conclusion": conclusion,
            "started_at": started, "completed_at": completed}


def _runc_job(job_id, name, branch, status, conclusion, steps):
    """One job, as GitHub's jobs read sends it: its branch, its steps, and its own finish (none while it runs)."""
    done = status == "completed"
    return {"id": job_id, "run_id": RUNC_RUN, "run_attempt": 1, "name": name, "status": status, "conclusion": conclusion,
            "head_branch": branch, "head_sha": "a" * 40, "started_at": steps[0]["started_at"],
            "completed_at": steps[-1]["completed_at"] if done else None, "steps": steps}


def _runc_flight():
    """Incident 1 as the read shows it: duo-ui still in progress. Its long flat-pass step ended 37 s before the cancel, and the
    next step, close the Duo, began 24 s before it."""
    steps = [_runc_step(1, "set up job", "completed", "success", "2026-12-04T05:45:50Z", "2026-12-04T05:46:00Z"),
             _runc_step(2, "flat pass", "completed", "success", "2026-12-04T05:46:05Z", RUNC_T_FLAT_END),
             _runc_step(3, "close the Duo", "in_progress", None, RUNC_T_NEXT_START, None)]
    return [_runc_job(101, "duo-ui", "feat-duo", "in_progress", None, steps)]


def _runc_done():
    """Every job completed, the last step of each 2 h before the cancel."""
    lint = [_runc_step(1, "run lint", "completed", "success", "2026-12-04T04:45:00Z", RUNC_T_2H)]
    flat = [_runc_step(1, "flat pass", "completed", "success", "2026-12-04T03:46:00Z", RUNC_T_2H)]
    return [_runc_job(201, "lint", "feat-duo", "completed", "success", lint),
            _runc_job(202, "duo-ui", "feat-duo", "completed", "success", flat)]


def _runc_running(branch):
    """duo-ui in progress: its last finished step ended 2 h before the cancel, and its current step began 8 s after that."""
    steps = [_runc_step(1, "flat pass", "completed", "success", "2026-12-04T03:46:00Z", RUNC_T_2H),
             _runc_step(2, "close the Duo", "in_progress", None, RUNC_T_2H_NEXT, None)]
    return [_runc_job(202, "duo-ui", branch, "in_progress", None, steps)]


def _runc_gap():
    """The Unguarded gap as the read shows it: a long step (flat pass) in progress since 2 h before the cancel, after a step that
    ended 2 h before it. The rule reads the last step end, so this run passes."""
    steps = [_runc_step(1, "set up job", "completed", "success", "2026-12-04T04:49:30Z", RUNC_T_2H),
             _runc_step(2, "flat pass", "in_progress", None, RUNC_T_2H_NEXT, None)]
    return [_runc_job(301, "duo-ui", "feat-duo", "in_progress", None, steps)]


def _build_run_cancel():
    make_fake_gh(RUNC_FLIGHT, "main", jobs=_runc_flight(), count_file=RUNC_COUNT)
    make_fake_gh(RUNC_DONE, "main", jobs=_runc_done(), count_file=RUNC_COUNT)
    make_fake_gh(RUNC_DEFAULT, "main", jobs=_runc_running("main"), count_file=RUNC_COUNT)
    make_fake_gh(RUNC_OLD, "main", jobs=_runc_running("feat-duo"), count_file=RUNC_COUNT)
    make_fake_gh(RUNC_BROKEN, "main", broken=True, count_file=RUNC_COUNT)
    make_fake_gh(RUNC_GAP, "main", jobs=_runc_gap(), count_file=RUNC_COUNT)
    make_fake_gh(RUNC_SLOW, "main", jobs=_runc_flight(), delay_s=12)


lazy_fixture([RUNC_FLIGHT, RUNC_DONE, RUNC_DEFAULT, RUNC_OLD, RUNC_BROKEN, RUNC_GAP, RUNC_SLOW], _build_run_cancel)


def runc_bash(name, command, expected, fake, cwd=RPR_NOSEL, **kw):
    """A Bash cancel, or a quoted mention, judged on one fake's jobs. A deny names the run-cancel rule. `kw` holds carries or lacks."""
    sh(name, command, expected, rule=RUNC_RULE if expected == "deny" else None, cwd=cwd, env_path=_rpr_env(fake), env=RUNC_ENV, **kw)


def runc_mcp(name, expected, fake, **kw):
    """The MCP cancel_workflow_run call, judged on one fake's jobs. It names the run through its own input, not a command."""
    add(name, expected, rule=RUNC_RULE if expected == "deny" else None, tool=RUNC_MCP, cwd=RPR_NOSEL,
        env_path=_rpr_env(fake), env=RUNC_ENV, **kw, **RUNC_MCP_INPUT)


# THE REMEDY of a refusal of a moving run (RUNC_FLIGHT). The window is the time since a step finished. The refusal never tells the
# session that the run counts as hung, or that it may cancel once the window passes. Fragments only: the whole text is not pinned.
RUNC_REMEDY = {"carries": (("since a step finished", "since its last step finished"),),
               "lacks": ("counts as hung", "newest step end", "may cancel", "can cancel")}

# REFUSED. Each scenario is refused in every form, and each is red on the old code: the old guard lets every cancel through.
RUNC_SCENARIOS = (
    ("every job is completed", RUNC_DONE),
    ("a job in progress whose step finished 37 s before the cancel and whose next step began 24 s before it", RUNC_FLIGHT),
    ("the run is on the default branch, its job in progress and its last step 2 h old", RUNC_DEFAULT),
)


def _runc_refused():
    for scenario, fake in RUNC_SCENARIOS:
        remedy = RUNC_REMEDY if fake == RUNC_FLIGHT else {}
        for command, label in RUNC_BASH:
            runc_bash("run-cancel: %s, %s, is refused" % (label, scenario), command, "deny", fake, **remedy)
        runc_mcp("run-cancel: the MCP cancel_workflow_run call, %s, is refused" % scenario, "deny", fake, **remedy)


_runc_refused()
# No total: the jobs read says nothing for 12 s, far under the silence window, so it is read to the end and the cancel is judged.
runc_bash("run-cancel: a jobs read that answers after 12 s is read to the end, and the cancel of a moving run is refused",
          RUNC_BASH[0][0], "deny", RUNC_SLOW)


# ALLOWED. The controls: each passes on the old code too. The in-progress run is the control beside the refusals (same job, its
# last step 2 h old, on a feature branch), and the failed read is the recommended default (owner question 95).
def _runc_allowed():
    for command, label in RUNC_BASH:
        runc_bash("run-cancel: %s, a job in progress whose last step finished 2 h before the cancel, is allowed" % label,
                  command, "allow", RUNC_OLD)
        runc_bash("run-cancel: %s, the jobs read fails, is allowed (%s)" % (label, RUNC_OWNER_Q), command, "allow", RUNC_BROKEN)
    runc_mcp("run-cancel: the MCP cancel_workflow_run call, a job in progress whose last step finished 2 h before, is allowed",
             "allow", RUNC_OLD)
    runc_mcp("run-cancel: the MCP cancel_workflow_run call, the jobs read fails, is allowed (%s)" % RUNC_OWNER_Q, "allow", RUNC_BROKEN)
    # Quoted and heredoc text only mentions the command. The fake is one whose run is all done, so a guard that read the text as a
    # cancel would refuse it, and the case would fail.
    runc_bash("run-cancel: a quoted gh run cancel is text, not a cancel, and is allowed",
              'echo "gh run cancel %d"' % RUNC_RUN, "allow", RUNC_DONE)
    runc_bash("run-cancel: a quoted gh api cancel is text, not a cancel, and is allowed",
              'echo "gh api -X POST repos/y/x/actions/runs/%d/cancel"' % RUNC_RUN, "allow", RUNC_DONE)
    runc_bash("run-cancel: a gh run cancel in a heredoc body is text, not a cancel, and is allowed",
              "cat <<'EOF'\ngh run cancel %d\nEOF" % RUNC_RUN, "allow", RUNC_DONE)


_runc_allowed()

# THE UNGUARDED GAP, an allowed control. A cancel in the middle of a long step passes when the last step ended past the window: the
# rule reads the last step end, not how long the current step has run. Passes on the old code too. The record lists it under Unguarded.
runc_bash("run-cancel: Unguarded gap, gh run cancel in the middle of a long step whose last step ended past the window, is allowed",
          RUNC_BASH[0][0], "allow", RUNC_GAP)


def _runc_log(command, fake, tool_input=None):
    """(the argv of each gh call the guard made for one cancel, its verdict, the reason it printed). A Bash cancel names `command`;
    the MCP call names `tool_input`. The call log is RUNC_COUNT, reset first."""
    materialize(fake)
    if os.path.exists(RUNC_COUNT):
        os.remove(RUNC_COUNT)
    case = _rr_case(command, RPR_NOSEL, _rpr_env(fake))
    case["env"] = RUNC_ENV
    if tool_input is not None:
        case["tool"] = RUNC_MCP
        case["tool_input"] = dict(tool_input)
    got, reason = decide(case)
    rows = []
    if os.path.exists(RUNC_COUNT):
        with open(RUNC_COUNT, encoding="utf-8") as log:
            rows = [json.loads(line) for line in log if line.strip()]
    return rows, got, reason


def _runc_run_reads(rows):
    """The calls in `rows` that read a run: any argv token that names a run's route."""
    return [row for row in rows if any("actions/runs/" in token for token in row)]


# THE COST PIN. Each cancel form makes exactly one gh call, on a run that is moving and on one that is not. Why: the guard reads
# the run's jobs once, steps included. A second read (a run view, a job list) would double the cost of every cancel the guard sees.
def _runc_reads(command, fake, tool_input=None):
    """(the gh calls the guard made for one cancel, its verdict). A Bash cancel names `command`; the MCP call names `tool_input`."""
    rows, got, _reason = _runc_log(command, fake, tool_input)
    return len(rows), got


def runc_cost_case():
    """Each cancel form makes exactly one gh call, whatever its verdict. Why: the cost of a cancel is one read, so a second read
    would show here before it reached a run."""
    for fake, want, state in ((RUNC_OLD, "allow", "a job in progress, its last step 2 h old"),
                              (RUNC_FLIGHT, "deny", "a job in progress, a step 37 s old")):
        for command, label in RUNC_BASH:
            calls, got = _runc_reads(command, fake)
            if got != want:
                return False, "%s on %s is %s, want %s before its read is counted" % (label, state, got, want)
            if calls != 1:
                return False, "%s on %s makes %d gh call(s), want exactly 1" % (label, state, calls)
        calls, got = _runc_reads(None, fake, tool_input=RUNC_MCP_INPUT)
        if got != want:
            return False, "the MCP cancel_workflow_run call on %s is %s, want %s before its read is counted" % (state, got, want)
        if calls != 1:
            return False, "the MCP cancel_workflow_run call on %s makes %d gh call(s), want exactly 1" % (state, calls)
    return True, "a cancel makes exactly one gh call, whatever its form and whatever the verdict"


RUNC_COST_LABEL = "run-cancel: a cancel makes exactly one gh call, whatever its form and whatever the verdict"
LOG_FAMILY[RUNC_COST_LABEL] = FAMILY
LOG_CHECKS = LOG_CHECKS + ((RUNC_COST_LABEL, runc_cost_case),)


# THE READ'S REPO. A cancel of a named repo's run reads that repo's jobs. `-R y/x` after the verb is the control: the guard already
# reads it. `GH_REPO=y/x` before the verb parses to no repo, so its read goes to the folder's own repo, which may hold another run
# with the same id. Each form is refused on the moving run first, so the read is one the guard made for a refused cancel.
RUNC_REPO_FORMS = (("gh run cancel %d -R y/x" % RUNC_RUN, "gh run cancel -R y/x"),
                   ("GH_REPO=y/x gh run cancel %d" % RUNC_RUN, "GH_REPO=y/x gh run cancel"))


def runc_repo_case():
    """The jobs read of a named repo's run targets that repo's route. Why: a read that names no repo reads run 98765 from the
    folder's own repo, so a cancel of y/x's run could judge another repo's run."""
    for command, label in RUNC_REPO_FORMS:
        rows, got, _reason = _runc_log(command, RUNC_FLIGHT)
        if got != "deny":
            return False, "%s on a moving run is %s, want deny before its read is checked" % (label, got)
        routes = [token for row in rows for token in row if token.endswith(RUNC_JOBS)]
        if not routes:
            return False, "%s made no jobs read, want one of %s" % (label, RUNC_REPO_JOBS)
        if not any(route.startswith(RUNC_REPO_JOBS) for route in routes):
            return False, "%s read %s, want %s" % (label, routes[0], RUNC_REPO_JOBS)
    return True, "a cancel of a named repo's run reads that repo's jobs, for -R and for GH_REPO"


RUNC_REPO_LABEL = "run-cancel: a cancel of a named repo's run reads that repo's jobs, for -R and for GH_REPO=y/x"
LOG_FAMILY[RUNC_REPO_LABEL] = FAMILY
LOG_CHECKS = LOG_CHECKS + ((RUNC_REPO_LABEL, runc_repo_case),)


# THE FALSE-ALARM CONTROLS. Each form here is allowed and reads no run: a run's view, rerun and list, and a GET of the cancel route.
# They are judged on the moving run, so a guard that read them as a cancel would refuse them. Why: a guard that refuses these is
# ignored on the day it is right, and each look at a run would cost a read it does not need.
RUNC_QUIET = (("gh run view %d" % RUNC_RUN, "gh run view"),
              ("gh run rerun %d" % RUNC_RUN, "gh run rerun"),
              ("gh run list", "gh run list"),
              ("gh api /repos/y/x/actions/runs/1/cancel", "gh api GET of the cancel route"))
# `gh run watch` is a wait, which the waiter guard refuses on its own rule. This control asserts only that run-cancel does not refuse
# it, and that it reads no run.
RUNC_WATCH = ("gh run watch %d" % RUNC_RUN, "gh run watch")


def runc_quiet_case():
    """Each view, rerun, list, GET of the cancel route and watch makes no read of a run, and run-cancel does not refuse it. Why: a
    refusal or a read on these forms would cost a call on every look at a run, and a false refusal teaches the session to route
    around the guard."""
    for command, label in RUNC_QUIET:
        rows, got, _reason = _runc_log(command, RUNC_FLIGHT)
        if got != "allow":
            return False, "%s on a moving run is %s, want allow" % (label, got)
        if _runc_run_reads(rows):
            return False, "%s made a read of the run, want none" % label
    command, label = RUNC_WATCH
    rows, got, reason = _runc_log(command, RUNC_FLIGHT)
    if printed_rule(reason) == RUNC_RULE:
        return False, "%s is refused by run-cancel, want it not refused by run-cancel: %s" % (label, reason[:90])
    if _runc_run_reads(rows):
        return False, "%s made a read of the run, want none" % label
    return True, "a run view, rerun, list, GET of the cancel route or watch reads no run and is not a cancel"


RUNC_QUIET_LABEL = "run-cancel: a run view, rerun, list, GET of the cancel route or watch reads no run and is not a cancel"
LOG_FAMILY[RUNC_QUIET_LABEL] = FAMILY
LOG_CHECKS = LOG_CHECKS + ((RUNC_QUIET_LABEL, runc_quiet_case),)


# `rerun-after-body-edit-guard`. A CI re-run replays the event of the run it repeats, so a job that reads the pull request body
# (lint/check_debt_retire.py reads GITHUB_EVENT_PATH) still judges the body as it stood at that run's push. So a re-run after a
# body edit that no push followed reads the old body. The note says so and names a new commit, the act that reads the new body.
# Each transcript holds the session's earlier calls, one line each; the guard judges the re-run that comes after them.
RERUN_CALL = "gh run rerun %d" % RUNC_RUN
RERUN_FAILED = "gh run rerun %d --failed" % RUNC_RUN
RERUN_BODY_EDIT = "gh pr edit 12 --body 'the new summary'"
RERUN_TITLE_EDIT = "gh pr edit 12 --title x"
RERUN_PUSH = "git push origin HEAD:lane-x"
RERUN_TRANSCRIPTS = {                                   # name -> the earlier calls, as (tool, input)
    "edit": [("Bash", {"command": RERUN_BODY_EDIT})],
    "edit-push": [("Bash", {"command": RERUN_BODY_EDIT}), ("Bash", {"command": RERUN_PUSH})],
    "mcp-edit": [("mcp__github__update_pull_request", {"pullNumber": 12, "body": "the new summary"})],
    "title-edit": [("Bash", {"command": RERUN_TITLE_EDIT})],
    "no-edit": [("Bash", {"command": "git status"})],
}


def rerun_path(name):
    return os.path.join(RUNC_DIR, "rerun-%s.jsonl" % name)


def _rerun_line(index, tool, tool_input):
    return json.dumps({"type": "assistant", "message": {"role": "assistant", "content": [
        {"type": "tool_use", "id": "rr-%d" % index, "name": tool, "input": tool_input}]}})


def _build_rerun_transcripts():
    os.makedirs(RUNC_DIR, exist_ok=True)
    for name, calls in RERUN_TRANSCRIPTS.items():
        with open(rerun_path(name), "w", encoding="utf-8") as handle:
            handle.write("".join(_rerun_line(i, tool, tool_input) + "\n" for i, (tool, tool_input) in enumerate(calls)))


lazy_fixture([rerun_path(name) for name in RERUN_TRANSCRIPTS], _build_rerun_transcripts)
# A re-run after a body edit with no push is never refused. It is allowed and leaves a note: one context line on stdout that
# names the old body and a new commit. The session reads stdout only; an exit-0 hook's stderr never reaches it (hooks/guard_core.py).
# decide() reads that line as "unparsable", so each shape is judged on its stdout (note_of in tests/lift_line.py).
RERUN_NOTE_FRAGMENTS = ("old body", "new commit")
RERUN_NOTE_SHAPES = (                                    # (what it is, tool, tool input, transcript): one row each
    ("a re-run after a body edit", "Bash", {"command": RERUN_CALL}, rerun_path("edit")),
    ("a re-run of the failed jobs after a body edit", "Bash", {"command": RERUN_FAILED}, rerun_path("edit")),
    ("a re-run after an MCP body edit", "Bash", {"command": RERUN_CALL}, rerun_path("mcp-edit")),
    ("an MCP re-run of the workflow run after a body edit", RUNC_MCP,
     {"method": "rerun_workflow_run", "owner": "y", "repo": "x", "run_id": RUNC_RUN}, rerun_path("edit")),
    ("an MCP re-run of the failed jobs after a body edit", RUNC_MCP,
     {"method": "rerun_failed_jobs", "owner": "y", "repo": "x", "run_id": RUNC_RUN}, rerun_path("edit")),
)


def rerun_note_case(what, tool, tool_input, transcript):
    """One shape of a re-run after a body edit with no push is allowed, and its stdout is one note that names the old body and a
    new commit. Why: a refusal costs the whole run and the rerun reads the same old body, so the session needs the note, not a
    refusal."""
    def check():
        case = _rr_case("", NOGIT)
        case.update(tool=tool, tool_input=dict(tool_input), transcript=transcript)
        got, reason = decide(case)
        note = lift_line.note_of(case.get("stdout", ""))
        if got == "deny":
            return False, "%s is refused, want allowed with a note: %s" % (what, reason[:90])
        if got != "unparsable" or note is None:
            return False, "%s is %s with no note on stdout, want allowed with a note" % (what, got)
        missing = [fragment for fragment in RERUN_NOTE_FRAGMENTS if fragment not in note]
        if missing:
            return False, "%s: the note on stdout does not name %r" % (what, missing[0])
        return True, "%s is allowed, and its note names the old body and a new commit" % what
    return check


for _what, _tool, _tool_input, _transcript in RERUN_NOTE_SHAPES:
    _label = "rerun-after-body-edit: %s is allowed, and its note names the old body and a new commit" % _what
    LOG_FAMILY[_label] = FAMILY
    LOG_CHECKS = LOG_CHECKS + ((_label, rerun_note_case(_what, _tool, _tool_input, _transcript)),)
sh("rerun-after-body-edit: a re-run after a body edit and a later push is allowed", RERUN_CALL,
   "allow", transcript=rerun_path("edit-push"), cwd=NOGIT, silent=True)
sh("rerun-after-body-edit: a re-run after a title edit is allowed", RERUN_CALL,
   "allow", transcript=rerun_path("title-edit"), cwd=NOGIT, silent=True)
sh("rerun-after-body-edit: a re-run with no body edit in the session is allowed", RERUN_CALL,
   "allow", transcript=rerun_path("no-edit"), cwd=NOGIT, silent=True)
add("rerun-after-body-edit: an MCP re-run with no body edit in the session is allowed", "allow", tool=RUNC_MCP,
    cwd=NOGIT, transcript=rerun_path("no-edit"), silent=True, method="rerun_workflow_run", owner="y", repo="x", run_id=RUNC_RUN)
