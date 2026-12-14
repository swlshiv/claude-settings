"""The guard's run-cancel family: a session's cancel or re-run of a CI run.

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
  rerun-after-body-edit-guard
      noted, never refused. A re-run (`gh run rerun`, a `gh api` POST to a rerun route, or the MCP re-run methods) when the
      caller's transcript holds a pull request body edit with no later push gets one context line. No GitHub read.
"""
import os
import re
import subprocess
import sys

from guard_core import (SHELL_TOOLS, cap_safe, inline_script, lint_dir, resolve_default_base, segment_tokens,
                        split_segments, strip_heredoc_bodies)
import guard_core  # attribute call keeps `refuse` readable by rule_audit
from guard_merge import (DISPATCH_REPO_NAME, READY_PAGE_MCP_TOOL, READY_PUSH_LIST_SECONDS, _gh_root_repo_flag, gh_api_parts,
                         gh_call_of, gh_root_repo_value, git_call_of, merge_module)
from guard_push_delete import DEFAULT_BRANCH_FALLBACK, push_target
from _nowindow import HANG_SECONDS_DEFAULT  # the one hang definition: a job whose step ended inside it is not hung


# A cancel of a CI run whose jobs show it moving or finished (rule run-cancel).
# Why it refuses and where it passes: decision run-cancel.
# Mistake: a session cancels a run as hung just after its long step ended green, or cancels a run that is finished. Harm: the
# run's hour of work is lost and reruns (decision run-cancel holds the measured cases).
# Window: HANG_SECONDS_DEFAULT, imported and never copied. A job whose step ended that recently is not hung by the repo's own
# definition (decision hang-stop).
# UNGUARDED GAP (passes): a cancel in the middle of a long step passes, because the rule reads the last step end and not how
# long the current step has run.
# Cost: only a cancel reads GitHub, one `gh api` read of the run's jobs under the deadline READY_PUSH_LIST_SECONDS (the
# pattern of _ready_push_pulls). A failed read, a timed-out read, or an unreadable run id passes. No log, timer or process.
MCP_TOOL = "mcp__github__actions_run_trigger"
MCP_METHOD = "cancel_workflow_run"
CANCEL_ROUTE = re.compile(r"^(?:https?://[^/\s]+)?/?(?:repos/([^/\s]+)/([^/\s]+)/)?actions/runs/(\d+)/(?:force-)?cancel/?$")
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
    "Remedy: let the run go on and read its result. The window is the time since a step finished; it ends at %s, in %d s, "
    "and its end alone does not make the run hung. A step that is truly stuck is the hang stop's case (decision hang-stop). "
    + RUN_CANCEL_CITE
)


def _repo_name(text: str):
    """OWNER/NAME from a `-R` or GH_REPO value (a URL or HOST/OWNER/NAME too), or "" when it names none or holds a shell expansion."""
    found = None if "$" in (text or "") or "`" in (text or "") else DISPATCH_REPO_NAME.match(text or "")
    return found.group(1) if found else ""


def cancel_of(rest):
    """(run id, repo) of a `gh run cancel <id>` or a `gh api` POST to .../cancel or .../force-cancel, read from gh_call_of's
    tokens, else None. `repo` is OWNER/NAME or "" for the folder's own repo. A `gh api` call is read by gh_api_parts, so each
    option that takes a value is skipped before the route, and a field or input flag with no method is a POST."""
    if not rest:
        return None
    if rest[0] == "api":
        parts = gh_api_parts(rest[1:])
        if parts is None:
            return None
        method, fields, route, repo = parts
        found = CANCEL_ROUTE.match(route or "")
        if not found or (method or ("POST" if fields else "GET")) != "POST":
            return None
        named = "%s/%s" % (found.group(1), found.group(2)) if found.group(1) and "{" not in found.group(1) + found.group(2) else ""
        return found.group(3), named or _repo_name(repo)
    if rest[:2] != ["run", "cancel"] or "-h" in rest or "--help" in rest:
        return None
    run, repo, index = None, "", 2
    while index < len(rest):
        taken = _gh_root_repo_flag(rest, index)
        if taken:
            repo = gh_root_repo_value(rest, index, taken)
            index += taken
            continue
        if run is None and not rest[index].startswith("-"):
            run = rest[index]
        index += 1
    return (run, _repo_name(repo)) if run and run.isdigit() else None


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


# A CI re-run after a pull request body edit with no push (rule rerun-after-body-edit-guard).
# Mistake: a session fixes a red check by editing the pull request body, then re-runs the run. A re-run replays the event of
# the run it repeats, so a job that reads the body from it (lint/check_debt_retire.py reads GITHUB_EVENT_PATH) judges the old
# text. Harm: the re-run is red again, and its whole run time is lost. The re-run is never refused, because most jobs read no
# body: the session gets one context line. Decision rerun-after-body-edit-guard holds the limits.
# Cost: a substring test per shell call; only a call that re-runs reads the caller's transcript, once, and a context line
# appends one row to the guard log. No GitHub read, process or timer.
RERUN_ROUTE = re.compile(r"^(?:https?://[^/\s]+)?/?(?:repos/[^/\s]+/[^/\s]+/)?"
                         r"actions/(?:runs/[^/\s]+/rerun(?:-failed-jobs)?|jobs/[^/\s]+/rerun)/?$")
PULL_ROUTE = re.compile(r"(?:^|/)pulls/[^/\s]+/?$")
MCP_RERUN_METHODS = ("rerun_workflow_run", "rerun_failed_jobs")
MCP_PUSH_TOOLS = ("mcp__github__push_files", "mcp__github__create_or_update_file", "mcp__github__delete_file",
                  "mcp__github__update_pull_request_branch")
RERUN_CONTEXT = (
    "rerun-after-body-edit-guard: this session edited a pull request body and has pushed nothing since. A re-run replays "
    "the event of the run it repeats, so its jobs read the old body. If a job reads the body, give the pull request a new "
    "commit and push it (an empty commit will do); the run that starts reads the new body. "
    "(decision rerun-after-body-edit-guard, a re-run after a body edit reads the old body)"
)


def _api_act(args) -> str:
    """"rerun" or "edit" for a `gh api` call that re-runs CI or writes a pull request's body field, else ""."""
    parts = gh_api_parts(args)
    if parts is None:
        return ""
    method, route = parts[0] or ("POST" if parts[1] else "GET"), parts[2] or ""
    if method == "POST" and RERUN_ROUTE.match(route):
        return "rerun"
    body = parts[1] and any(arg.startswith(("body=", "-fbody=", "-Fbody=", "--field=body=", "--raw-field=body="))
                            for arg in args)
    return "edit" if body and method != "GET" and PULL_ROUTE.search(route) else ""


def shell_acts(command: str) -> list:
    """The body edits, pushes and re-runs of one shell command, in order, each "edit", "push" or "rerun"."""
    acts = []
    for segment in split_segments(strip_heredoc_bodies(command)):
        tokens = segment_tokens(segment) or []
        script = inline_script(tokens) if tokens else ""
        if script:
            acts += shell_acts(script)
            continue
        git = git_call_of(segment)
        if git is not None:
            if git[0] == "push" and "--dry-run" not in git[1] and "-n" not in git[1]:
                acts.append("push")
            continue
        rest = gh_call_of(segment)
        if not rest or "-h" in rest or "--help" in rest:
            continue
        if rest[:2] == ["run", "rerun"]:
            acts.append("rerun")
        elif rest[:2] == ["pr", "edit"]:
            import guard_cite  # a later family, read at call time: the one reader of a call's body flags
            if any(guard_cite.message_sources(rest[2:], "edit")):
                acts.append("edit")
        elif rest[0] == "api":
            found = _api_act(rest[1:])
            if found:
                acts.append(found)
    return acts


def _use_acts(use) -> list:
    """The acts of one transcript tool_use."""
    name, given = use.get("name"), use.get("input")
    given = given if isinstance(given, dict) else {}
    if name in SHELL_TOOLS:
        command = given.get("command")
        if not isinstance(command, str) or not any(word in command for word in ("push", "edit", "pulls")):
            return []
        return shell_acts(command)
    if name == READY_PAGE_MCP_TOOL:  # the one home of the MCP update tool's name
        return ["edit"] if "body" in given else []
    return ["push"] if name in MCP_PUSH_TOOLS else []


def body_unpushed(call) -> bool:
    """True when the caller's transcript (an agent's own) holds a pull request body edit with no later push. A call that
    failed or was refused changed nothing and counts for nothing. A transcript that cannot be read is False."""
    path = call.transcript
    if not isinstance(path, str) or not path:
        return False
    payload = call.payload if isinstance(call.payload, dict) else {}
    agent = payload.get("agent_id")
    if isinstance(agent, str) and agent:
        from guard_checkout import AGENT_ID  # a later family, read at call time
        import own_session
        if AGENT_ID.match(agent):
            path = own_session.agent_transcript_path(path, agent)
    lint = lint_dir()
    if lint not in sys.path:
        sys.path.insert(0, lint)
    try:
        import _transcript
        records = _transcript.read_transcript(path)
    except (OSError, ValueError, ImportError):
        return False
    failed = _transcript.failed_tool_use_ids(records)
    current = payload.get("tool_use_id")  # the call under judgment may already be a record: its own words are judged apart
    stale = False
    for rec in records:
        if rec.get("type") != "assistant":
            continue
        for use in _transcript.tool_uses(rec):
            if use.get("id") in failed or (current and use.get("id") == current):
                continue
            for act in _use_acts(use):
                if act != "rerun":
                    stale = act == "edit"
    return stale


def leave_rerun_context(tool: str):
    """Log the re-run and add its context line (guard_core.CALL_CONTEXT), once per call."""
    if RERUN_CONTEXT not in guard_core.CALL_CONTEXT:
        guard_core.record(tool, "noted", "rerun-after-body-edit-guard", "re-run after a body edit")
        guard_core.CALL_CONTEXT.append(RERUN_CONTEXT)


def rerun_shell_hit(call):
    """Leave the context line on a Bash or PowerShell re-run while a body edit, from the transcript or earlier in this
    call, has no push."""
    stripped = getattr(call, "stripped", None)
    if not stripped or "rerun" not in stripped:
        return
    acts = shell_acts(stripped)
    if "rerun" not in acts:
        return
    stale = body_unpushed(call)
    for act in acts:
        if act != "rerun":
            stale = act == "edit"
        elif stale:
            leave_rerun_context(call.tool)


def shell_hit(call):
    """The family's shell rules, in order."""
    rerun_shell_hit(call)
    cancel_shell_hit(call)


def cancel_shell_hit(call):
    """Refuse a Bash or PowerShell cancel of a run whose jobs show it moving, finished, or on the default branch. The repo is
    the call's -R, else the GH_REPO its own prefix or an earlier `export` sets, else the hook's own GH_REPO, which gh reads
    for the jobs read too (ci_wake.prefix_repo and exported_repo, the one reading of GH_REPO)."""
    stripped = getattr(call, "stripped", None)
    if not stripped or "cancel" not in stripped:
        return
    import ci_wake
    exported = ""
    for segment in split_segments(stripped):
        rest = gh_call_of(segment)
        tokens = segment_tokens(segment) or []
        if rest is None:
            new = ci_wake.exported_repo(tokens)
            exported = exported if new is None else new
            continue
        found = cancel_of(rest)
        if found:
            repo = found[1] or _repo_name(ci_wake.prefix_repo(tokens, exported) or os.environ.get("GH_REPO", ""))
            judge(call.tool, found[0], repo, push_target(segment, stripped, call.cwd)[0] or call.cwd)


def hit(call):
    """Refuse the MCP cancel_workflow_run call, or leave the context line on a re-run method after a body edit, on the same
    reading as the shell forms."""
    tool_input = call.tool_input if isinstance(call.tool_input, dict) else {}
    if call.tool == MCP_TOOL and tool_input.get("method") in MCP_RERUN_METHODS and body_unpushed(call):
        leave_rerun_context(call.tool)
    if call.tool != MCP_TOOL or tool_input.get("method") != MCP_METHOD:
        return
    run, owner, name = str(tool_input.get("run_id", "")), str(tool_input.get("owner", "")), str(tool_input.get("repo", ""))
    if run.isdigit() and NAME_PART.match(owner) and NAME_PART.match(name):
        judge(call.tool, run, "%s/%s" % (owner, name), call.cwd)


# INSTALL_ID = "uninstalled"
