"""The guard's run-cancel family: the run-cancel rule on a session's cancel of a CI run.

guard.py is the only entry point, and it calls these checks in its fixed order. Other files reach
these names through `guard`.

Rule index:

  run-cancel
      deny. A cancel of a CI run (`gh run cancel <id>`, `gh api -X POST .../actions/runs/<id>/cancel` or
      `/force-cancel`, or the MCP call mcp__github__actions_run_trigger with method cancel_workflow_run) when the run's
      jobs show a cancel would lose work: the run's branch is the default branch, or every job is completed, or a job in
      progress finished a step within HANG_SECONDS_DEFAULT (hooks/_nowindow.py) seconds before the clock. One REST read:
      actions/runs/<id>/jobs, whose steps come in the same response. A failed read passes, with one stderr line, as
      ready-pr-push does. An owner override lifts it. Quoted and heredoc text that only mentions the command is no cancel.
"""
import re
import subprocess
import sys

from guard_core import cap_safe, resolve_default_base, split_segments
import guard_core  # attribute call keeps `refuse` readable by rule_audit
from guard_merge import DISPATCH_REPO_NAME, READY_PUSH_LIST_SECONDS, _gh_root_repo_flag, gh_call_of, merge_module
from guard_push_delete import DEFAULT_BRANCH_FALLBACK, push_target
from _nowindow import HANG_SECONDS_DEFAULT  # the one hang definition: a job whose step ended inside it is not hung


# A cancel of a CI run whose jobs show it moving or finished (rule run-cancel).
# THE PICK: the Mac lane's and the Sim Manager's pick after a refuter consult, not an owner ruling; the owner was told at 02:57 CST Dec 4, 2026 and may overrule.
# Mistake: a session cancels a run as hung 37 s after its long step ended green, or cancels a run that is finished. Harm: the
# run's hour of work is lost and reruns. (Two measured cases on mailaudit PR 427, about 1 h of reruns each; the first is run
# 47274485039, duo-ui.)
# Window: HANG_SECONDS_DEFAULT, imported and never copied. A job whose step ended that recently is not hung by the repo's own
# definition (decision hang-stop).
# UNGUARDED GAP (passes): a cancel in the middle of a long step passes, because the rule reads the last step end and not how
# long the current step has run.
# Cost: only a cancel reads GitHub, one `gh api` read of the run's jobs under the deadline READY_PUSH_LIST_SECONDS (the
# pattern of _ready_push_pulls). A failed read, a timed-out read, or an unreadable run id passes. No log, timer or process.
MCP_TOOL = "mcp__github__actions_run_trigger"
MCP_METHOD = "cancel_workflow_run"
CANCEL_ROUTE = re.compile(r"^(?:https?://[^/\s]+)?/?(?:repos/([^/\s]+)/([^/\s]+)/)?actions/runs/(\d+)/(?:force-)?cancel/?$")
POST_FLAGS = ("-X", "--method")
NAME_PART = re.compile(r"^[\w.-]+$")
RUN_CANCEL_WARNING = "run-cancel: the jobs read failed (%s), so the cancel is allowed unchecked (decision run-cancel)"
RUN_CANCEL_CITE = "(decision run-cancel, a cancel reads the run's step times first) "
DONE_REASON = (
    "Rule (CI runs): every job of run %s is completed, so there is nothing left to stop. "
    "Remedy: read the run's result and act on it; a new push starts a new run. "
    + RUN_CANCEL_CITE
)
DEFAULT_REASON = (
    "Rule (CI runs): run %s is on the default branch (%s), and each default-branch run is the one verdict for its merge. "
    "Remedy: let it finish and read its result; to change what it tests, merge a new change. "
    + RUN_CANCEL_CITE
)
MOVING_REASON = (
    "Rule (CI runs): job %s of run %s finished a step %d s ago, and a job whose step ended inside the %d s hang window is "
    "moving, not hung (decision hang-stop). Stopping it loses the work of every step before. "
    "Remedy: the window ends at %s, in %d s. Read the run's jobs again after that time; the run counts as hung when its "
    "newest step end is older than the window. "
    + RUN_CANCEL_CITE
)


def _flag_value(args, index):
    """(value, tokens taken) of a gh api option at `index` that carries one, else (None, 0): `-X POST`, `-XPOST`, `--method=POST`."""
    arg = args[index]
    if arg in POST_FLAGS:
        return (args[index + 1] if index + 1 < len(args) else ""), 2
    if arg.startswith("--method="):
        return arg[len("--method="):], 1
    if arg.startswith("-X") and len(arg) > 2 and not arg.startswith("--"):
        return arg[2:].removeprefix("="), 1
    return None, 0


def _repo_name(text: str):
    """OWNER/NAME from a `-R` value (a URL or HOST/OWNER/NAME too), or "" when it names none."""
    found = DISPATCH_REPO_NAME.match(text or "")
    return found.group(1) if found else ""


def cancel_of(rest):
    """(run id, repo) of a `gh run cancel <id>` or a `gh api` POST to .../cancel or .../force-cancel, read from gh_call_of's
    tokens, else None. `repo` is OWNER/NAME or "" for the folder's own repo."""
    if not rest:
        return None
    args = rest[2:] if rest[:2] == ["run", "cancel"] else rest[1:] if rest[:1] == ["api"] else None
    if args is None or "-h" in args or "--help" in args:
        return None
    is_api = rest[0] == "api"
    repo, run, route, post, index = "", None, None, False, 0
    while index < len(args):
        arg = args[index]
        taken = _gh_root_repo_flag(args, index)
        if taken:
            repo = args[index + 1] if taken == 2 and index + 1 < len(args) else arg.split("=", 1)[-1] if arg.startswith("--repo=") else arg[2:].removeprefix("=")
            index += taken
            continue
        value, taken = _flag_value(args, index) if is_api else (None, 0)
        if taken:
            post = post or value.upper() == "POST"
            index += taken
            continue
        if not arg.startswith("-"):
            if is_api and route is None:
                route = arg
            elif not is_api and run is None:
                run = arg
        index += 1
    if not is_api:
        return (run, _repo_name(repo)) if run and run.isdigit() else None
    found = CANCEL_ROUTE.match(route or "")
    if not found or not post:
        return None
    named = "%s/%s" % (found.group(1), found.group(2)) if found.group(1) and "{" not in found.group(1) + found.group(2) else ""
    return found.group(3), named or _repo_name(repo)


def _when(text):
    """The UTC instant of a GitHub time such as 2026-12-04T06:49:05Z, or None when it does not read."""
    from datetime import datetime, timezone
    if not isinstance(text, str) or not text:
        return None
    try:
        at = datetime.fromisoformat(text[:-1] + "+00:00" if text[-1] in "Zz" else text)
    except ValueError:
        return None
    return at if at.tzinfo else at.replace(tzinfo=timezone.utc)


def read_jobs(run: str, repo: str, where: str):
    """(jobs, "") of the run's jobs, steps included, in one read; (None, why) when the read cannot run."""
    module = merge_module()
    if module is None:
        return None, "the merge tool could not be loaded"
    try:
        with module.shared_deadline(READY_PUSH_LIST_SECONDS):
            host = module.Host(required="protection", cwd=where, repo=repo or None)
            jobs = host.pages("actions/runs/%s/jobs" % run, "jobs")
    except subprocess.TimeoutExpired:  # its text names the resolved program path
        return None, "a read timed out after %d s" % READY_PUSH_LIST_SECONDS
    except Exception as e:  # a Stop, a missing gh, malformed JSON: all unread
        return None, " ".join(str(e).split()) or type(e).__name__
    return [job for job in jobs if isinstance(job, dict)], ""


def verdict_of(run: str, jobs, repo: str, where: str):
    """(reason, matched) when the run's jobs refuse a cancel, else None."""
    import local_time  # the one home of the clock, which LOCAL_TIME_NOW replaces in tests
    from datetime import timedelta
    if not jobs:
        return None  # no job is listed yet (a run still queued): nothing shows it moving or done
    defaults = set(DEFAULT_BRANCH_FALLBACK)
    if not repo:  # a named repo has its own default branch, which this folder's does not tell
        local = resolve_default_base(where)
        if local:
            defaults.add(local.removeprefix("origin/"))
    for job in jobs:
        if job.get("head_branch") in defaults:
            return DEFAULT_REASON % (run, job["head_branch"]), "run on the default branch"
    if all(job.get("status") == "completed" for job in jobs):
        return DONE_REASON % run, "every job completed"
    now = local_time.clock()
    window = timedelta(seconds=HANG_SECONDS_DEFAULT)
    moving = []
    for job in jobs:
        if job.get("status") != "in_progress":
            continue
        ends = [end for end in (_when(step.get("completed_at")) for step in job.get("steps") or [] if isinstance(step, dict)) if end]
        if ends and now - max(ends) < window:
            moving.append((max(ends), job.get("name") or job.get("id")))
    if moving:
        ended, name = max(moving, key=lambda row: row[0])
        until = ended + window
        return (MOVING_REASON % (name, run, (now - ended).total_seconds(), HANG_SECONDS_DEFAULT,
                                 until.strftime("%H:%M:%SZ"), max(0, int((until - now).total_seconds()))),
                "job in progress, a step ended in the window")
    return None


def judge(tool: str, run: str, repo: str, where: str):
    """Read the run's jobs once and refuse a cancel they show would lose work. A failed read passes with one stderr line."""
    jobs, why = read_jobs(run, repo, where)
    if jobs is None:
        print(RUN_CANCEL_WARNING % cap_safe(why, 120), file=sys.stderr)
        return
    found = verdict_of(run, jobs, repo, where)
    if found:
        guard_core.refuse(tool, "deny", "run-cancel", found[0], "cancel run %s: %s" % (run, found[1]))


def shell_hit(call):
    """Refuse a Bash or PowerShell cancel of a run whose jobs show it moving, finished, or on the default branch."""
    stripped = getattr(call, "stripped", None)
    if not stripped or "cancel" not in stripped:
        return
    for segment in split_segments(stripped):
        found = cancel_of(gh_call_of(segment))
        if found:
            judge(call.tool, found[0], found[1], push_target(segment, stripped, call.cwd)[0] or call.cwd)


def hit(call):
    """Refuse the MCP cancel_workflow_run call on the same reading as the shell forms."""
    tool_input = call.tool_input if isinstance(call.tool_input, dict) else {}
    if call.tool != MCP_TOOL or tool_input.get("method") != MCP_METHOD:
        return
    run, owner, name = str(tool_input.get("run_id", "")), str(tool_input.get("owner", "")), str(tool_input.get("repo", ""))
    if run.isdigit() and NAME_PART.match(owner) and NAME_PART.match(name):
        judge(call.tool, run, "%s/%s" % (owner, name), call.cwd)


# INSTALL_ID = "uninstalled"
