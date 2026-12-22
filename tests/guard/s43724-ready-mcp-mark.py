# section 43724
FAMILY = "ready-mcp-mark-guard"
#
# `ready-mcp-mark-guard`. A ready mark by the GitHub MCP update tool (draft false) is allowed only when the merge tool's
# ready checks passed on the pull request's current head. `merge <pr> --ready` writes no durable record of that pass:
# run_ready_checks (merge/merge_ready_pass.py) prints one stdout line, `merge: the ready checks (...) pass on <sha9>.`, and the line
# reaches the guard only through the session transcript, as the result of the Bash call. So the rule reads the session's
# own transcript for a `merge <pr> --ready` call whose result names a passing run for the head the pull request now has.
# The rule also reads a passing run that an agent this session spawned ran, and a background run whose completed notice this session
# saw. Each counted pass must name its head (decision ready-mcp-mark-guard).
import own_session  # noqa: E402  the one home of an agent's transcript path (hooks/own_session.py agent_transcript_path)
#
# THE FIXTURE. The records-page-ready fixture (section 16449). GHREADY_CURRENT is feat-current, whose records page is current,
# so records-page-ready allows the mark on main. Each case below changes only its transcript (or the call's draft field),
# so the verdict comes from this rule alone. A pass on feat-current^ is a pass on an older head of the same pull request.

RPM_RULE = "ready-mcp-mark-guard"
RPM = os.path.join(ROOT, "readymark")                          # the transcripts of these cases, under this run's folder
RPM_NO_PASS = os.path.join(RPM, "no-pass.jsonl")               # a Bash call that is not a ready run
RPM_OLD_PASS = os.path.join(RPM, "pass-older-head.jsonl")      # a pass on feat-current^, the head before feat-current
RPM_PASS = os.path.join(RPM, "pass-current-head.jsonl")        # a pass on feat-current, the current head
RPM_CLAIM_PASS = os.path.join(RPM, "pass-claim-head.jsonl")    # a pass on feat-claim, then the Record-claim stop of the draft step
sys.path.insert(0, os.path.join(REPO, "merge"))
import merge as ready_merge  # noqa: E402  the one home of READY_PASS_FMT: the bracket case builds its pass line from it, never a copy
RPM_BRACKET_PASS = os.path.join(RPM, "bracket-check-pass-current-head.jsonl")  # a pass whose checks hold a bracket (a real check name), on feat-current
RPM_BRACKET_OLD = os.path.join(RPM, "bracket-check-pass-older-head.jsonl")     # the same pass, on feat-current^
RPM_REMEDY = ("merge 12 --ready",)                              # the refusal names the ready run the session must make
RPM_TARGET_LACKS = ("update_pull_request", "gh pr ready")       # the refusal never names the forbidden mark (the target)
RPM_CONFIRM_PASS = os.path.join(RPM, "confirm-pass-current-head.jsonl")   # `merge 12 --confirm` on the draft: a pass on feat-current
RPM_CONFIRM_OLD = os.path.join(RPM, "confirm-pass-older-head.jsonl")      # the same run, a pass on feat-current^
RPM_FAST_PASS = os.path.join(RPM, "fast-checks-pass-current-head.jsonl")  # `merge 12 --fast-checks`: the same pass line, and no records step
RPM_NOCHECKS_PASS = os.path.join(RPM, "no-checks-current-head.jsonl")     # a ready run in a repo with no ready checks, its records line on feat-current
RPM_NOCHECKS_OLD = os.path.join(RPM, "no-checks-older-head.jsonl")        # the same run, its records line on feat-current^
RPM_DRY_PASS = os.path.join(RPM, "dry-merge-pass-current-head.jsonl")     # a ready run on a dev-base head that lacks the dev tip: the pass on its dry merge
RPM_DRY_OLD = os.path.join(RPM, "dry-merge-pass-older-head.jsonl")        # the same pass, its dry-merge line naming the head before it
RPM_NOT_DEFAULT = "merge: dev is not the default branch (main). The records page is rebuilt only for it. Nothing was pushed."
RPM_NO_CHECKS = "merge: this repo declares no ready checks (merge.readyChecks), so the draft step runs none."
RPM_DRAFT_LINE = "merge: #12 stays a draft. Mark it ready after its draft run shows."
RPM_UNCHECKED_PASS = os.path.join(RPM, "unchecked-current-head.jsonl")  # a ready run on a base other than the default, no ready checks: its unchecked line names feat-dev-behind
RPM_UNCHECKED_OLD = os.path.join(RPM, "unchecked-older-head.jsonl")     # the same run, its unchecked line naming feat-dev-behind^
RPM_CLAIM_STOP = os.path.join(RPM, "claim-stop-current-head.jsonl")     # a ready run that stops on a Record-claim head, no ready checks: the stop names feat-claim
RPM_CLAIM_STOP_OLD = os.path.join(RPM, "claim-stop-older-head.jsonl")   # the same stop, naming feat-claim^
# Background runs (`merge 12 --ready` with run_in_background, or moved to the background by its timeout). The pass reaches the guard when the session reads the run's
# output file in the transcript (a Read or a Bash cat of its path), or when a completed notice for the run names that file (ruling of 11:01 CST Nov 30, 2026). After
# such a notice the guard opens the file on disk. With neither a read nor a completed notice it never opens the file.
RPM_BG_READ = os.path.join(RPM, "bg-read.jsonl")                # a ready run on the current head, its output read by Read
RPM_BG_CAT = os.path.join(RPM, "bg-cat.jsonl")                  # the same run, its output read by a Bash cat
RPM_BG_OLD = os.path.join(RPM, "bg-older-head.jsonl")           # a ready run whose output read shows a pass on feat-current^
RPM_BG_FAILED = os.path.join(RPM, "bg-failed.jsonl")            # a ready run whose output read shows a failed ready check on the current head
RPM_BG_NEVER = os.path.join(RPM, "bg-never-read.jsonl")         # a ready run whose output file holds the pass, and no read of it is in the transcript
RPM_BG_NOTICE = os.path.join(RPM, "bg-notice.jsonl")            # a ready run with a completed notice that names no output text, and no read of the output
RPM_BG_OTHER = os.path.join(RPM, "bg-other-job.jsonl")          # a read of the output of a background wrapper script (no ready flag in its call), whose output holds the pass
RPM_BG_FAST = os.path.join(RPM, "bg-fast-checks.jsonl")         # a background `--fast-checks` run whose output read shows the pass
RPM_OTHER_PR = os.path.join(RPM, "other-pr-pass.jsonl")         # a foreground `merge 13 --ready` whose pass is the current head of #12
RPM_SKIPPED_PASS = os.path.join(RPM, "skipped-pass-current-head.jsonl")  # a ready run whose pass skipped one listed action step, on feat-current
RPM_SKIPPED_OLD = os.path.join(RPM, "skipped-pass-older-head.jsonl")     # the same pass, skipped step and all, on feat-current^
RPM_VERDICT_PASS = os.path.join(RPM, "verdict-pass-current-head.jsonl")  # `verdict merge 12 --ready`: verdict's PASS line, then the ready-pass line it keeps, on feat-current
RPM_VERDICT_ONLY = os.path.join(RPM, "verdict-pass-line-only.jsonl")     # the same wrapped run, whose result is verdict's PASS line alone
RPM_NOCHECKS_VERDICT = os.path.join(RPM, "verdict-nochecks-current-head.jsonl")  # `verdict merge 12 --ready` in a repo with no ready checks, on feat-current: verdict's real output
RPM_NOCHECKS_VERDICT_OLD = os.path.join(RPM, "verdict-nochecks-older-head.jsonl")  # the same run, whose kept lines name feat-current^
RPM_FG_PATH = os.path.join(RPM, "fg-path-no-marker.jsonl")  # a foreground ready call whose result names an output file and carries no backgroundTaskId, then a read of that file
RPM_MOVED_PASS = os.path.join(RPM, "moved-pass-current-head.jsonl")  # a ready run the harness moved to the background after its timeout (no run_in_background key), then a read of its output
# Wrapper scripts (ruling 23:24 CST Dec 12, 2026). A call with no ready flag in its text stands for the pass line its own result holds. A call whose own
# text holds a ready line (an echoed one) counts for nothing, and an agent's scripts are not read this way.
RPM_SCRIPT_PASS = os.path.join(RPM, "script-pass-current-head.jsonl")  # a foreground wrapper script whose result holds the pass on feat-current
RPM_SCRIPT_OLD = os.path.join(RPM, "script-pass-older-head.jsonl")     # the same call, its result holds the pass on feat-current^
RPM_SCRIPT_ECHO = os.path.join(RPM, "script-echo-pass.jsonl")          # a call that echoes the pass on feat-current from its own text; its result is that line
RPM_SCRIPT_AGENT = os.path.join(RPM, "script-agent-pass.jsonl")        # this session spawned AGENT_SCRIPT, whose wrapper script's result holds the pass on feat-current
# Remedy text: a refusal whose session holds a background start for `merge <pr> --ready` on the same pull request, with its output path, and
# no later read of that path, names the path and says to Read it once the run finishes, then repeat the call. The verdict stays refuse.
RM_OTHER_PR = os.path.join(RPM, "remedy-other-pr.jsonl")         # a background `merge 13 --ready` start; its file names #13
RM_READ_NOPASS = os.path.join(RPM, "remedy-read-no-pass.jsonl")  # a background ready run whose output is read, and the read holds no pass
RM_WATCH_CMD = "gh pr checks 12 --watch"                         # a shell call with no ready flag that names #12: a background job, and no ready run
RM_WATCH_SAME_PR = os.path.join(RPM, "remedy-watch-same-pr.jsonl")  # RM_WATCH_CMD started in the background and still going: no completed notice, output unread
# Completed notices (ruling of 11:01 CST Nov 30, 2026). A notice names its job's output file; a run started by a ready call counts once it completes.
RPM_BG_NOTICE_OLD = os.path.join(RPM, "bg-notice-older-head.jsonl")        # a ready run and its completed notice; its output holds a pass on feat-current^
RPM_BG_NOTICE_UNSTARTED = os.path.join(RPM, "bg-notice-unstarted.jsonl")  # a completed notice for a background wrapper script (no ready flag in its call), whose output holds a pass; no ready run started it
RPM_BG_NOTICE_FAILED = os.path.join(RPM, "bg-notice-failed.jsonl")        # a ready run whose notice says it failed; its output holds a pass on feat-current
RPM_BG_NOTICE_NOPASS = os.path.join(RPM, "bg-notice-no-pass.jsonl")       # a ready run whose completed notice names an output with the FAIL text and no pass line
RPM_BG_NOTICE_NOSTART = os.path.join(RPM, "bg-notice-no-start.jsonl")     # a completed notice naming an output that no call of this transcript started; the output holds a pass on feat-current
# Agent runs (ruling of 11:01 CST Nov 30, 2026). The session's own Agent call starts an agent; the agent's transcript is agent-<id>.jsonl in the
# folder beside the session's transcript (own_session.agent_transcript_path). Each agent id below is the one its Agent call's result names.
RPM_AGENT_PASS = os.path.join(RPM, "agent-pass-now.jsonl")          # this session spawned agent AGENT_NOW; its own ready run passed on feat-current
RPM_AGENT_OLD = os.path.join(RPM, "agent-pass-older.jsonl")         # this session spawned agent AGENT_OLD; its ready run passed on feat-current^
RPM_AGENT_STRAY = os.path.join(RPM, "agent-stray.jsonl")            # this session spawned AGENT_OWN (no ready run); a stray agent file holds a pass on feat-current
RPM_AGENT_FOREIGN = os.path.join(RPM, "agent-foreign.jsonl")        # this session spawned AGENT_FOREIGN, whose file sits only in another session's folder
RPM_AGENT_OTHER = os.path.join(RPM, "agent-other-session.jsonl")    # another session: it spawned AGENT_FOREIGN, and its folder holds that agent's pass on feat-current
AGENT_NOW = "a1f0e9d8c7b6a501"
AGENT_OLD = "a1f0e9d8c7b6a502"
AGENT_OWN = "a1f0e9d8c7b6a503"
AGENT_STRAY = "a1f0e9d8c7b6a504"
AGENT_FOREIGN = "a1f0e9d8c7b6a505"
AGENT_TAIL = "a1f0e9d8c7b6a506"
RPM_AGENT_TAIL = os.path.join(RPM, "agent-pass-tail.jsonl")  # this session spawned AGENT_TAIL; its ready pass sits before the last read cap of its file
AGENT_SCRIPT = "a1f0e9d8c7b6a507"


def _rpm_pass(sha):
    """The stdout line of run_ready_checks on a pass, as the Bash result carries it."""
    return "merge: the ready checks (check invariants) pass on %s." % sha[:9]


def _rpm_pass_skipped(sha, skipped):
    """The stdout line of run_ready_checks on a pass beside `skipped` listed action steps this tool cannot run, as the Bash result carries it."""
    return "merge: the ready checks (check invariants) pass on %s, %d skipped." % (sha[:9], skipped)


RPM_WRAPPER_CMD = "bash ready-wait.sh 12"  # a wrapper script that runs the ready checks: its call text holds no ready flag, so it is no ready run


def _rpm_ready_run(tool_id, *results):
    """One paired Bash call, `merge 12 --ready`, whose result lines are `results`."""
    return [role_use(tool_id, "Bash", {"command": MERGE_SHIM + " 12 --ready"}), role_result(tool_id, "\n".join(results))]


def _rpm_wrapper_run(tool_id, *results):
    """One paired Bash call, the wrapper script RPM_WRAPPER_CMD, whose result lines are `results`."""
    return [role_use(tool_id, "Bash", {"command": RPM_WRAPPER_CMD}), role_result(tool_id, "\n".join(results))]


def _rpm_echo_command(line):
    """The command text of a call that echoes the ready pass line `line`."""
    return "echo '%s'" % line


def _rpm_echo_run(tool_id, line):
    """One paired Bash call that echoes the ready pass line `line` from its own text. Its result is that line."""
    return [role_use(tool_id, "Bash", {"command": _rpm_echo_command(line)}), role_result(tool_id, line)]


def _rpm_verdict_run(tool_id, *results):
    """One paired Bash call, `verdict merge 12 --ready`, whose result lines are `results`: verdict's PASS line, then what it keeps of the run."""
    return [role_use(tool_id, "Bash", {"command": "verdict " + MERGE_SHIM + " 12 --ready"}), role_result(tool_id, "\n".join(results))]


def _rpm_verdict_output(name, printed):
    """verdict's real output for a run that prints the lines `printed`: a fake merge command in this run's folder prints them, and this
    checkout's bin/verdict wraps it, so the text is what verdict keeps. Its log goes in this run's folder, never the system temp dir."""
    script = os.path.join(RPM, "%s.py" % name)
    with open(script, "w", encoding="utf-8") as handle:
        handle.write("".join("print(%r)\n" % line for line in printed))
    env = {key: value for key, value in os.environ.items() if not key.startswith("VERDICT_")}
    env["VERDICT_LOG"] = os.path.join(RPM, "%s.log" % name)
    done = subprocess.run([sys.executable, os.path.join(REPO, "bin", "verdict"), sys.executable, script],
                          capture_output=True, text=True, env=env, timeout=120)
    _rpr_need(done.returncode == 0, "verdict exits %d on the fake merge run %s: %s" % (done.returncode, name, done.stderr[-300:]))
    return done.stdout.rstrip("\n")


def _rpm_verdict_real(name, printed):
    """One paired Bash call, `verdict merge 12 --ready`, whose result is verdict's real output for the run `name` (_rpm_verdict_output)."""
    return [role_use("verdict-%s" % name, "Bash", {"command": "verdict " + MERGE_SHIM + " 12 --ready"}),
            role_result("verdict-%s" % name, _rpm_verdict_output(name, printed))]


def _rpm_run(tool_id, args, *results):
    """One paired Bash call, `merge 12 <args>`, whose result lines are `results`."""
    return [role_use(tool_id, "Bash", {"command": MERGE_SHIM + " 12 " + args}), role_result(tool_id, "\n".join(results))]


def _rpm_records_current(sha):
    """The line draft_step prints when the head's records page is current (merge/merge_ready_pass.py, draft_step)."""
    return "merge: the records page on feat-current at %s is current. Nothing was pushed." % sha[:9]


def _rpm_dry_line(head, dry):
    """The line a dry merge must print, which merge.py does not print yet: the pull request head it merged, then the dry merge's sha.
    open_merge_worktree commits the dry merge with that head as its first parent, so the line ties the pass's sha to the head."""
    return "merge: the dry merge of %s into dev is %s." % (head[:9], dry[:9])


def _rpm_unchecked_line(head):
    """The line the draft step prints on a base other than the default, with no ready checks: the one line that names its head (merge/merge.py)."""
    return "merge: the draft step ran no checks on #12 at %s. Nothing was pushed." % head[:9]


def _rpm_bracket_checks():
    """The real ready checks of this repo (merge.readyChecks in .github/stamp.json, read here, never copied). Scope before subject: the list is
    non-empty and one of its names holds a bracket, so the pass built from it holds one."""
    import json
    with open(os.path.join(REPO, ready_merge.DEFAULT_CONFIG), encoding="utf-8") as handle:
        names = json.load(handle)["merge"]["readyChecks"]
    _rpr_need(bool(names) and any(")" in name for name in names), "merge.readyChecks in the repo's config holds no name with a bracket")
    return names


def _rpm_bracket_pass(sha):
    """The pass line merge prints (merge.READY_PASS_FMT) for the real ready checks, one of which holds a bracket."""
    return ready_merge.READY_PASS_FMT.format(checks=", ".join(_rpm_bracket_checks()), sha=sha[:9])


def _rpm_claim_stop(sha):
    """The stop a head that holds a Record-claim prints on a ready run (merge/merge_ready_pass.py, draft_step), as the Bash result carries it."""
    return ("merge: %s on feat-claim holds a Record-claim (D-002), so the draft step adds no page commit on top of it. "
            "Mark #12 ready by hand, then run --confirm again. Nothing was pushed." % sha[:9])


def _rpm_bg_output(job):
    """The output file the harness names for background job `job`, in this run's folder."""
    return os.path.join(RPM, "bg-%s.output" % job)


def _rpm_numbered(text):
    """The text as the Read tool prints it: each line with its line number and a tab."""
    return "\n".join("%6d\t%s" % (number, line) for number, line in enumerate(text.split("\n"), 1))


def _rpm_tool_result(job=None):
    """The structured toolUseResult of a Bash call, as the harness writes it: a background job names its ID in backgroundTaskId,
    and a foreground call has none."""
    result = {"stdout": "", "stderr": "", "interrupted": False, "isImage": False, "noOutputExpected": False}
    if job is not None:
        result["backgroundTaskId"] = job
    return result


def _rpm_bg_start(tool_id, job, command):
    """A Bash call that the session started with run_in_background, and its start result: the job ID and the output file it names."""
    return [role_use(tool_id, "Bash", {"command": command, "run_in_background": True}),
            role_result(tool_id, "Command running in background with ID: %s. Output is being written to: %s" % (job, _rpm_bg_output(job)),
                        _rpm_tool_result(job))]


def _rpm_moved_start(tool_id, job, command):
    """A Bash call with a timeout that the harness moved to the background: no run_in_background key. Its result is the harness's
    moved text, which names the job and the output file, and its toolUseResult carries the job ID."""
    text = ("Command was moved to the background (ID: %s) after running for 180s. Output is being written to: %s. "
            "You will be notified when it completes. It is running now: do not start a second copy while it runs. "
            "If it is no longer needed, stop it with TaskStop. No output had been read from it when it was moved. "
            "A program that buffers its output, or a pipe into one such as tail, can keep the output file empty until the "
            "command finishes. To check interim output, use Read on that file path." % (job, _rpm_bg_output(job)))
    return [role_use(tool_id, "Bash", {"command": command, "timeout": 180000}),
            role_result(tool_id, text, _rpm_tool_result(job))]


def _rpm_bg_read(tool_id, job, text):
    """A Read call of background job `job`'s output file, and its result."""
    return [role_use(tool_id, "Read", {"file_path": _rpm_bg_output(job)}), role_result(tool_id, _rpm_numbered(text))]


def _rpm_bg_cat(tool_id, job, text):
    """A Bash cat of background job `job`'s output file, and its result. The command names no ready flag."""
    return [role_use(tool_id, "Bash", {"command": "cat " + _rpm_bg_output(job)}), role_result(tool_id, text)]


def _rpm_bg_notice(job, command_text, tool_id, status="completed", code=0):
    """The completion notice of background job `job` as the transcript holds it, in the shape a real session holds: the task ID, the
    tool-use ID of the call that started the job, the output file, the status and a summary, and no output text. The origin sits at
    the record's top level."""
    outcome = "completed" if status == "completed" else "failed"
    body = ("<task-notification>\n<task-id>%s</task-id>\n<tool-use-id>%s</tool-use-id>\n<output-file>%s</output-file>\n<status>%s</status>\n"
            "<summary>Background command \"%s\" %s (exit code %d)</summary>\n</task-notification>"
            % (job, tool_id, _rpm_bg_output(job), status, command_text, outcome, code))
    return json.dumps({"type": "user", "origin": {"kind": "task-notification"}, "message": {"role": "user", "content": body}})


def _rpm_agent_spawn(tool_id, agent, description):
    """The Agent call this session made to start `agent` in the background, and its start result: the async-start toolUseResult, which
    names the agent's ID (the shape hooks/reread_check.py reads from a real start)."""
    text = "Async agent launched successfully.\nagentId: %s" % agent
    return [role_use(tool_id, "Agent", {"description": description, "prompt": "Run the ready checks on this pull request.",
                                        "run_in_background": True}),
            role_result(tool_id, text, {"isAsync": True, "status": "async_launched", "agentId": agent, "description": description})]


def _rpm_read_cap():
    """READY_OUTPUT_READ_MAX as hooks/guard_merge.py holds it, read with the ast (the guard is not imported here): the bytes of an
    agent file the guard reads from its end. A constant that is not there stops the run, so a rename cannot leave the case unbounded."""
    with open(os.path.join(REPO, "hooks", "guard_merge.py"), encoding="utf-8") as handle:
        tree = ast.parse(handle.read(), filename="guard_merge.py")
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "READY_OUTPUT_READ_MAX" for t in node.targets):
            return ast.literal_eval(node.value)
    sys.exit("fixture setup failed: hooks/guard_merge.py has no READY_OUTPUT_READ_MAX, the read cap the agent-file case sits beyond")


def _build_agent_tail():
    """Lazily built (it is about the size of the read cap): this session spawned AGENT_TAIL, whose file holds the ready pass on the current head
    and then more filler records than the cap. The guard reads only the last cap bytes of the file, so it sees the filler and not the pass."""
    materialize(RPR)  # the records-page fixture: feat-current is the head the pass names
    current = _rpr_git(RPR_SEED, "rev-parse", "--verify", "feat-current")
    cap = _rpm_read_cap()
    os.makedirs(RPM, exist_ok=True)
    with open(RPM_AGENT_TAIL, "w", encoding="utf-8") as handle:
        handle.write("\n".join(_rpm_agent_spawn("spawn-tail", AGENT_TAIL, "ready checks, pass before the read cap")) + "\n")
    pass_rows = _rpm_ready_run("tail-ready", _rpm_pass(current), RPM_DRAFT_LINE)
    filler = []
    size = 0
    while size < cap + 200_000:  # filler records past the cap, each a user message no ready call makes
        row = role_said("filler %07d %s" % (len(filler), "x" * 960))
        filler.append(row)
        size += len(row) + 1
    path = own_session.agent_transcript_path(RPM_AGENT_TAIL, AGENT_TAIL)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(pass_rows + filler) + "\n")
    # Scope before subject: the filler after the pass is longer than the cap, so the cap cuts the pass out, and the pass is the one on the current head.
    _rpr_need(sum(len(row) + 1 for row in filler) > cap, "the filler after the pass does not reach past the read cap, so the case would allow")
    _rpr_need(_rpm_pass(current) in "\n".join(pass_rows), "the tail agent's pass is not on the current head")


lazy_fixture([RPM_AGENT_TAIL], _build_agent_tail)


def _build_readymark():
    materialize(RPR)  # the records-page fixture: its heads and fake gh answers are the ones these transcripts name
    os.makedirs(RPM, exist_ok=True)
    current = _rpr_git(RPR_SEED, "rev-parse", "--verify", "feat-current")
    older = _rpr_git(RPR_SEED, "rev-parse", "--verify", "feat-current^")
    claim = _rpr_git(RPR_SEED, "rev-parse", "--verify", "feat-claim")
    # Scope before subject: the older head is an ancestor of the current head, and the claim head is another pull request's head.
    _rpr_need(run_vcs(RPR_SEED, "merge-base", "--is-ancestor", older, current).returncode == 0,
              "feat-current^ is not an ancestor of feat-current, so it is no older head of it")
    _rpr_need(older != current and claim != current, "the heads of the ready-mark cases are not distinct")
    dev_behind = _rpr_git(RPR_SEED, "rev-parse", "--verify", "feat-dev-behind")
    dev_behind_older = _rpr_git(RPR_SEED, "rev-parse", "--verify", "feat-dev-behind^")
    dev_tip = _rpr_git(RPR_SEED, "rev-parse", "--verify", "dev")
    # Scope before subject: the dev-base head lacks the dev tip, its older head is its parent, the records-page repo declares no
    # ready checks, and the dev-base clone declares them. The dry merge is built the way open_merge_worktree builds it.
    _rpr_need(run_vcs(RPR_SEED, "merge-base", "--is-ancestor", dev_tip, dev_behind).returncode == 1,
              "feat-dev-behind holds the dev tip, so its dry merge is not the one the case names")
    _rpr_need(run_vcs(RPR_SEED, "merge-base", "--is-ancestor", dev_behind_older, dev_behind).returncode == 0,
              "feat-dev-behind^ is not an ancestor of feat-dev-behind, so it is no older head of it")
    _rpr_need("readyChecks" not in _rpr_git(RPR_REPO, "show", "HEAD:.github/stamp.json"),
              "the records-page repo declares ready checks, so its ready run would print a pass line")
    _rpr_need("readyChecks" in _rpr_git(RPR_DEV_BEHIND_CLONE, "show", "HEAD:.github/stamp.json"),
              "the dev-base clone declares no ready checks, so its ready run would print no dry-merge pass")
    dry_tree = _rpr_git(RPR_DEV_BEHIND_CLONE, "merge-tree", "--write-tree", dev_behind, dev_tip)
    dry = _rpr_git(RPR_DEV_BEHIND_CLONE, "commit-tree", dry_tree, "-p", dev_behind, "-p", dev_tip,
                   "-m", "dry merge of %s into dev" % dev_behind[:9])
    claim_older = _rpr_git(RPR_SEED, "rev-parse", "--verify", "feat-claim^")
    _rpr_need(run_vcs(RPR_SEED, "merge-base", "--is-ancestor", claim_older, claim).returncode == 0,
              "feat-claim^ is not an ancestor of feat-claim, so it is no older head of it")
    _rpr_need(_rpr_git(RPR_DEV_BEHIND_CLONE, "rev-parse", dry + "^1") == dev_behind
              and _rpr_git(RPR_DEV_BEHIND_CLONE, "rev-parse", dry + "^2") == dev_tip,
              "the dry merge does not hold the head as its first parent and the dev tip as its second")
    # The output file of each background job, as the run wrote it. The file is on disk for every job, so a guard that opened it without a
    # completed notice would see the pass of the never-read case. Scope before subject: each job has its own file, and the one never read exists on disk.
    ready_out = _rpm_pass(current) + "\n" + RPM_DRAFT_LINE
    outputs = {
        "bgread": ready_out,
        "bgcat": ready_out,
        "bgold": _rpm_pass(older) + "\n" + RPM_DRAFT_LINE,
        "bgfail": "the ready checks of %s against main FAIL:\n  lint: fail\n#12 stays a draft and nothing was pushed. "
                  "Fix it on the branch, push, and run --confirm again." % current[:9],
        "bgnever": ready_out,
        "bgnote": ready_out,
        "bgscript": _rpm_pass(current),
        "bgfast": _rpm_pass(current),
        "fgpass": ready_out,
        "bgmoved": ready_out,
        "rmother": _rpm_pass(current) + "\nmerge: #13 stays a draft. Mark it ready after its draft run shows.",
        "bgpartial": "merge: the ready checks (check invariants) are still running on %s." % current[:9],
        "bgoldnote": _rpm_pass(older) + "\n" + RPM_DRAFT_LINE,
        "bgfailpass": _rpm_pass(current) + "\n" + RPM_DRAFT_LINE,
        "bgnostart": ready_out,
        "rmwatch": "checks for #12 are still running on %s." % current[:9],
    }
    for job, text in outputs.items():
        with open(_rpm_bg_output(job), "w", encoding="utf-8") as handle:
            handle.write(text + "\n")
    _rpr_need(len({_rpm_bg_output(job) for job in outputs}) == len(outputs), "two background jobs share an output file")
    _rpr_need(os.path.isfile(_rpm_bg_output("bgnever")), "the never-read output file is missing, so that case would pin nothing")
    # Scope before subject: the watch call names pull request 12 as a whole token and holds no ready flag, so the remedy's token match finds it and no ready run does.
    _rpr_need("12" in RM_WATCH_CMD.split() and not any(flag in RM_WATCH_CMD for flag in ("--ready", "--confirm", "--fast-checks")),
              "the watch call holds a ready flag or no whole-token 12, so the case would pin nothing")
    # Scope before subject: each output holds the pass line of the head its case names, and the no-pass output holds no pass line.
    _rpr_need(_rpm_pass(current) in outputs["bgnote"] and _rpm_pass(older) in outputs["bgoldnote"]
              and _rpm_pass(current) in outputs["bgfailpass"] and _rpm_pass(current) in outputs["bgscript"]
              and "pass on" not in outputs["bgfail"], "a background output holds the wrong pass line, so its case would pin nothing")
    # The agent transcripts: each holds the ready run of its case, on the head that case names, and the stray id is named by no spawn of its session.
    agent_rows = {
        AGENT_NOW: _rpm_ready_run("agent-now-ready", _rpm_pass(current), RPM_DRAFT_LINE),
        AGENT_OLD: _rpm_ready_run("agent-old-ready", _rpm_pass(older), RPM_DRAFT_LINE),
        AGENT_OWN: [role_use("agent-own-ls", "Bash", {"command": "ls"}), role_result("agent-own-ls", "notes.txt")],
        AGENT_STRAY: _rpm_ready_run("agent-stray-ready", _rpm_pass(current), RPM_DRAFT_LINE),
        AGENT_FOREIGN: _rpm_ready_run("agent-foreign-ready", _rpm_pass(current), RPM_DRAFT_LINE),
        AGENT_SCRIPT: _rpm_wrapper_run("agent-script-ready", _rpm_pass(current), RPM_DRAFT_LINE),
    }
    spawns = {
        RPM_AGENT_PASS: _rpm_agent_spawn("spawn-now", AGENT_NOW, "ready checks in the foreground"),
        RPM_AGENT_OLD: _rpm_agent_spawn("spawn-old", AGENT_OLD, "ready checks on an older head"),
        RPM_AGENT_STRAY: _rpm_agent_spawn("spawn-own", AGENT_OWN, "a listing, no ready run"),
        RPM_AGENT_FOREIGN: _rpm_agent_spawn("spawn-foreign", AGENT_FOREIGN, "ready checks, in another folder"),
        RPM_AGENT_OTHER: _rpm_agent_spawn("spawn-other", AGENT_FOREIGN, "ready checks"),
        RPM_SCRIPT_AGENT: _rpm_agent_spawn("spawn-script", AGENT_SCRIPT, "a wrapper script"),
    }
    _rpr_need(_rpm_pass(current) in "\n".join(agent_rows[AGENT_NOW]), "the agent of the pass case does not hold the pass on the current head")
    _rpr_need(_rpm_pass(older) in "\n".join(agent_rows[AGENT_OLD]), "the agent of the older-head case does not hold the older pass")
    _rpr_need(AGENT_OWN in "\n".join(spawns[RPM_AGENT_STRAY]) and AGENT_STRAY not in "\n".join(spawns[RPM_AGENT_STRAY]),
              "the stray case's session spawns its own agent and never the stray one")
    # Scope before subject: the wrapper's call holds no ready flag, so only its output can make a pass; the echo call holds, in its own text,
    # the pass line the guard reads, which is what makes the guard count it for nothing.
    _rpr_need(not any(flag in RPM_WRAPPER_CMD for flag in ("--ready", "--confirm", "--fast-checks")),
              "the wrapper command holds a ready flag, so it is a ready run and not a script")
    _rpr_need(ready_merge.ready_line_pattern(ready_merge.READY_PASS_FMT).search(_rpm_echo_command(_rpm_pass(current))) is not None,
              "the echo command holds no pass line the guard reads, so its case would pin nothing")
    lines = {
        RPM_NO_PASS: _rpm_ready_run("ready-none", "merge: #12 stays a draft. Mark it ready after its draft run shows."),
        RPM_OLD_PASS: _rpm_ready_run("ready-old", _rpm_pass(older), "merge: #12 stays a draft. Mark it ready after its draft run shows."),
        RPM_PASS: _rpm_ready_run("ready-now", _rpm_pass(current), "merge: #12 stays a draft. Mark it ready after its draft run shows."),
        RPM_CLAIM_PASS: _rpm_ready_run(
            "ready-claim", _rpm_pass(claim),
            "merge: %s on feat-claim holds a Record-claim (D-002), so the draft step adds no page commit on top of it. "
            "Mark #12 ready by hand, then run --confirm again. Nothing was pushed." % claim[:9]),
        RPM_CONFIRM_PASS: _rpm_run("confirm-now", "--confirm", _rpm_pass(current), _rpm_records_current(current), RPM_DRAFT_LINE),
        RPM_CONFIRM_OLD: _rpm_run("confirm-old", "--confirm", _rpm_pass(older), RPM_DRAFT_LINE),
        RPM_FAST_PASS: _rpm_run("fast-now", "--fast-checks", _rpm_pass(current)),
        RPM_NOCHECKS_PASS: _rpm_ready_run("nochecks-now", RPM_NO_CHECKS, _rpm_records_current(current), RPM_DRAFT_LINE),
        RPM_NOCHECKS_OLD: _rpm_ready_run("nochecks-old", RPM_NO_CHECKS, _rpm_records_current(older), RPM_DRAFT_LINE),
        RPM_DRY_PASS: _rpm_ready_run("dry-now", RPM_NOT_DEFAULT, _rpm_dry_line(dev_behind, dry), _rpm_pass(dry), RPM_DRAFT_LINE),
        RPM_DRY_OLD: _rpm_ready_run("dry-old", RPM_NOT_DEFAULT, _rpm_dry_line(dev_behind_older, dry), _rpm_pass(dry), RPM_DRAFT_LINE),
        RPM_UNCHECKED_PASS: _rpm_ready_run("unchecked-now", RPM_NO_CHECKS, RPM_NOT_DEFAULT, _rpm_unchecked_line(dev_behind), RPM_DRAFT_LINE),
        RPM_UNCHECKED_OLD: _rpm_ready_run("unchecked-old", RPM_NO_CHECKS, RPM_NOT_DEFAULT, _rpm_unchecked_line(dev_behind_older), RPM_DRAFT_LINE),
        RPM_CLAIM_STOP: _rpm_ready_run("claim-stop-now", RPM_NO_CHECKS, _rpm_claim_stop(claim)),
        RPM_CLAIM_STOP_OLD: _rpm_ready_run("claim-stop-old", RPM_NO_CHECKS, _rpm_claim_stop(claim_older)),
        RPM_BRACKET_PASS: _rpm_ready_run("bracket-now", _rpm_bracket_pass(current), RPM_DRAFT_LINE),
        RPM_BRACKET_OLD: _rpm_ready_run("bracket-old", _rpm_bracket_pass(older), RPM_DRAFT_LINE),
        RPM_BG_READ: _rpm_bg_start("bg-read-start", "bgread", MERGE_SHIM + " 12 --ready") + _rpm_bg_read("bg-read-read", "bgread", outputs["bgread"]),
        RPM_BG_CAT: _rpm_bg_start("bg-cat-start", "bgcat", MERGE_SHIM + " 12 --ready") + _rpm_bg_cat("bg-cat-read", "bgcat", outputs["bgcat"]),
        RPM_BG_OLD: _rpm_bg_start("bg-old-start", "bgold", MERGE_SHIM + " 12 --ready") + _rpm_bg_read("bg-old-read", "bgold", outputs["bgold"]),
        RPM_BG_FAILED: _rpm_bg_start("bg-failed-start", "bgfail", MERGE_SHIM + " 12 --ready") + _rpm_bg_read("bg-failed-read", "bgfail", outputs["bgfail"]),
        RPM_BG_NEVER: _rpm_bg_start("bg-never-start", "bgnever", MERGE_SHIM + " 12 --ready"),
        RPM_BG_NOTICE: _rpm_bg_start("bg-notice-start", "bgnote", MERGE_SHIM + " 12 --ready")
        + [_rpm_bg_notice("bgnote", "merge 12 --ready", "bg-notice-start")],
        RPM_BG_NOTICE_OLD: _rpm_bg_start("bg-notice-old-start", "bgoldnote", MERGE_SHIM + " 12 --ready")
        + [_rpm_bg_notice("bgoldnote", "merge 12 --ready", "bg-notice-old-start")],
        RPM_BG_NOTICE_UNSTARTED: _rpm_bg_start("bg-notice-unstarted-start", "bgscript", RPM_WRAPPER_CMD)
        + [_rpm_bg_notice("bgscript", RPM_WRAPPER_CMD, "bg-notice-unstarted-start")],
        RPM_BG_NOTICE_FAILED: _rpm_bg_start("bg-notice-failed-start", "bgfailpass", MERGE_SHIM + " 12 --ready")
        + [_rpm_bg_notice("bgfailpass", "merge 12 --ready", "bg-notice-failed-start", status="failed", code=1)],
        RPM_BG_NOTICE_NOPASS: _rpm_bg_start("bg-notice-nopass-start", "bgfail", MERGE_SHIM + " 12 --ready")
        + [_rpm_bg_notice("bgfail", "merge 12 --ready", "bg-notice-nopass-start")],
        RPM_BG_NOTICE_NOSTART: [_rpm_bg_notice("bgnostart", "merge 12 --ready", "bg-notice-nostart-start")],
        RPM_AGENT_PASS: spawns[RPM_AGENT_PASS],
        RPM_AGENT_OLD: spawns[RPM_AGENT_OLD],
        RPM_AGENT_STRAY: spawns[RPM_AGENT_STRAY],
        RPM_AGENT_FOREIGN: spawns[RPM_AGENT_FOREIGN],
        RPM_AGENT_OTHER: spawns[RPM_AGENT_OTHER],
        RPM_BG_OTHER: _rpm_bg_start("bg-other-start", "bgscript", RPM_WRAPPER_CMD) + _rpm_bg_read("bg-other-read", "bgscript", outputs["bgscript"]),
        RPM_BG_FAST: _rpm_bg_start("bg-fast-start", "bgfast", MERGE_SHIM + " 12 --fast-checks") + _rpm_bg_read("bg-fast-read", "bgfast", outputs["bgfast"]),
        RPM_OTHER_PR: [role_use("other-pr-ready", "Bash", {"command": MERGE_SHIM + " 13 --ready"}),
                       role_result("other-pr-ready", _rpm_pass(current))],
        RPM_SKIPPED_PASS: _rpm_ready_run("skipped-now", _rpm_pass_skipped(current, 1), RPM_DRAFT_LINE),
        RPM_SKIPPED_OLD: _rpm_ready_run("skipped-old", _rpm_pass_skipped(older, 1), RPM_DRAFT_LINE),
        RPM_VERDICT_PASS: _rpm_verdict_run("verdict-now", "PASS %s (41.3s)" % (MERGE_SHIM + " 12 --ready"), _rpm_pass(current)),
        RPM_VERDICT_ONLY: _rpm_verdict_run("verdict-only", "PASS %s (41.3s)" % (MERGE_SHIM + " 12 --ready")),
        RPM_NOCHECKS_VERDICT: _rpm_verdict_real("nochecks-now", [RPM_NO_CHECKS, _rpm_records_current(current), RPM_DRAFT_LINE]),
        RPM_NOCHECKS_VERDICT_OLD: _rpm_verdict_real("nochecks-old", [RPM_NO_CHECKS, _rpm_records_current(older), RPM_DRAFT_LINE]),
        RPM_FG_PATH: [role_use("fg-path-start", "Bash", {"command": MERGE_SHIM + " 12 --ready"}),
                      role_result("fg-path-start", "Output is being written to: %s" % _rpm_bg_output("fgpass"), _rpm_tool_result())]
        + _rpm_bg_read("fg-path-read", "fgpass", outputs["fgpass"]),
        RPM_MOVED_PASS: _rpm_moved_start("moved-start", "bgmoved", MERGE_SHIM + " 12 --ready")
        + _rpm_bg_read("moved-read", "bgmoved", outputs["bgmoved"]),
        RPM_SCRIPT_PASS: _rpm_wrapper_run("script-now", _rpm_pass(current), RPM_DRAFT_LINE),
        RPM_SCRIPT_OLD: _rpm_wrapper_run("script-old", _rpm_pass(older), RPM_DRAFT_LINE),
        RPM_SCRIPT_ECHO: _rpm_echo_run("script-echo", _rpm_pass(current)),
        RPM_SCRIPT_AGENT: spawns[RPM_SCRIPT_AGENT],
        RM_OTHER_PR: _rpm_bg_start("remedy-other-start", "rmother", MERGE_SHIM + " 13 --ready"),
        RM_READ_NOPASS: _rpm_bg_start("remedy-nopass-start", "bgpartial", MERGE_SHIM + " 12 --ready")
        + _rpm_bg_read("remedy-nopass-read", "bgpartial", outputs["bgpartial"]),
        RM_WATCH_SAME_PR: _rpm_bg_start("remedy-watch-start", "rmwatch", RM_WATCH_CMD),
    }
    for path, rows in lines.items():
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("\n".join(rows) + "\n")
    # Each agent's transcript sits in the folder of the session that spawned it, where the harness writes it.
    for parent, agent in ((RPM_AGENT_PASS, AGENT_NOW), (RPM_AGENT_OLD, AGENT_OLD), (RPM_AGENT_STRAY, AGENT_OWN),
                          (RPM_AGENT_STRAY, AGENT_STRAY), (RPM_AGENT_OTHER, AGENT_FOREIGN), (RPM_SCRIPT_AGENT, AGENT_SCRIPT)):
        path = own_session.agent_transcript_path(parent, agent)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("\n".join(agent_rows[agent]) + "\n")
    # Scope before subject: the foreign agent's file sits in the other session's folder and not in the folder of the session that spawned it.
    _rpr_need(os.path.isfile(own_session.agent_transcript_path(RPM_AGENT_OTHER, AGENT_FOREIGN))
              and not os.path.exists(own_session.agent_transcript_path(RPM_AGENT_FOREIGN, AGENT_FOREIGN)),
              "the foreign agent's file is in the spawning session's folder, so the other-folder case would not be one")


lazy_fixture([RPM_NO_PASS, RPM_OLD_PASS, RPM_PASS, RPM_CLAIM_PASS, RPM_CONFIRM_PASS, RPM_CONFIRM_OLD, RPM_FAST_PASS,
              RPM_NOCHECKS_PASS, RPM_NOCHECKS_OLD, RPM_DRY_PASS, RPM_DRY_OLD,
              RPM_UNCHECKED_PASS, RPM_UNCHECKED_OLD, RPM_CLAIM_STOP, RPM_CLAIM_STOP_OLD,
              RPM_BG_READ, RPM_BG_CAT, RPM_BG_OLD, RPM_BG_FAILED, RPM_BG_NEVER, RPM_BG_NOTICE, RPM_BG_OTHER, RPM_BG_FAST,
              RPM_OTHER_PR, RPM_SKIPPED_PASS, RPM_SKIPPED_OLD, RPM_VERDICT_PASS, RPM_VERDICT_ONLY,
              RPM_NOCHECKS_VERDICT, RPM_NOCHECKS_VERDICT_OLD, RPM_FG_PATH, RPM_MOVED_PASS, RM_OTHER_PR, RM_READ_NOPASS, RM_WATCH_SAME_PR,
              RPM_BG_NOTICE_OLD, RPM_BG_NOTICE_UNSTARTED, RPM_BG_NOTICE_FAILED, RPM_BG_NOTICE_NOPASS, RPM_BG_NOTICE_NOSTART,
              RPM_AGENT_PASS, RPM_AGENT_OLD, RPM_AGENT_STRAY, RPM_AGENT_FOREIGN, RPM_AGENT_OTHER, RPM_BRACKET_PASS, RPM_BRACKET_OLD,
              RPM_SCRIPT_PASS, RPM_SCRIPT_OLD, RPM_SCRIPT_ECHO, RPM_SCRIPT_AGENT], _build_readymark)


def rpm_mcp(name, expected, transcript, fake=GHREADY_CURRENT, carries=(), lacks=(), cwd=RPR_REPO, **tool_input):
    """One MCP update call judged in the folder `cwd` (the records-page repo by default), with the transcript the case names.
    A deny must name RPM_RULE."""
    add(name, expected, rule=RPM_RULE if expected == "deny" else None, tool="mcp__github__update_pull_request",
        cwd=cwd, env_path=_rpr_env(fake), config=MERGECFG, transcript=transcript, carries=carries, lacks=lacks, **tool_input)


# Refused: a ready mark with no ready pass in the transcript, and one whose only ready pass is on an older head. The refusal names the ready run.
rpm_mcp("ready-mcp-mark: MCP draft false with no ready pass in the transcript is refused", "deny", RPM_NO_PASS,
        carries=RPM_REMEDY, lacks=RPM_TARGET_LACKS, owner="y", repo="x", pullNumber=12, draft=False)
rpm_mcp("ready-mcp-mark: MCP draft false after a ready pass on an older head is refused", "deny", RPM_OLD_PASS,
        carries=RPM_REMEDY, lacks=RPM_TARGET_LACKS, owner="y", repo="x", pullNumber=12, draft=False)
# Allowed: the pass on the current head, and the two calls that mark nothing ready (the false-alarm controls).
rpm_mcp("ready-mcp-mark: MCP draft false after a ready pass on the current head is allowed", "allow", RPM_PASS,
        owner="y", repo="x", pullNumber=12, draft=False)
# A pass whose checks list holds a bracket (a real check name such as "Workflow supply-chain audit (zizmor)") stands for its head like any other pass.
rpm_mcp("ready-mcp-mark: MCP draft false after a ready pass whose checks hold a bracket is allowed on its current head", "allow", RPM_BRACKET_PASS,
        owner="y", repo="x", pullNumber=12, draft=False)
rpm_mcp("ready-mcp-mark: MCP draft false after a ready pass whose checks hold a bracket is refused on an older head", "deny", RPM_BRACKET_OLD,
        carries=RPM_REMEDY, lacks=RPM_TARGET_LACKS, owner="y", repo="x", pullNumber=12, draft=False)
# A pass beside a listed action step this tool cannot run prints the skipped pass line, which stands for the head it names like the plain line.
rpm_mcp("ready-mcp-mark: MCP draft false after a skipped-step pass on the current head is allowed", "allow", RPM_SKIPPED_PASS,
        owner="y", repo="x", pullNumber=12, draft=False)
rpm_mcp("ready-mcp-mark: MCP draft false after a skipped-step pass on an older head is refused", "deny", RPM_SKIPPED_OLD,
        carries=RPM_REMEDY, lacks=RPM_TARGET_LACKS, owner="y", repo="x", pullNumber=12, draft=False)
# A ready run wrapped in verdict: verdict's PASS line, then the ready-pass line it keeps. The guard reads that line as it reads a bare run.
rpm_mcp("ready-mcp-mark: MCP draft false after a verdict-wrapped ready pass on the current head is allowed", "allow", RPM_VERDICT_PASS,
        owner="y", repo="x", pullNumber=12, draft=False)
# verdict's PASS line alone names no head, so a wrapped run whose output keeps no ready-pass line stands for nothing.
rpm_mcp("ready-mcp-mark: MCP draft false after a verdict PASS line with no kept ready-pass line is refused", "deny", RPM_VERDICT_ONLY,
        carries=RPM_REMEDY, lacks=RPM_TARGET_LACKS, owner="y", repo="x", pullNumber=12, draft=False)
# V2. `verdict merge <pr> --ready` in a repo with no merge.readyChecks: the result is verdict's real output, which keeps the lines that name
# the head (verdict's kept lines, the no-checks line and the records line). The guard reads the head from them, as it reads a bare run.
# Red on the built verdict: it keeps only a PASS line, so the guard finds no head and refuses the mark.
rpm_mcp("ready-mcp-mark: MCP draft false after a verdict-wrapped ready run with no ready checks, on the current head, is allowed", "allow",
        RPM_NOCHECKS_VERDICT, owner="y", repo="x", pullNumber=12, draft=False)
# The control: the same wrapped run on an older head is refused, and names the ready run as its remedy.
rpm_mcp("ready-mcp-mark: MCP draft false after a verdict-wrapped ready run with no ready checks, on an older head, is refused", "deny",
        RPM_NOCHECKS_VERDICT_OLD, carries=RPM_REMEDY, lacks=RPM_TARGET_LACKS, owner="y", repo="x", pullNumber=12, draft=False)
rpm_mcp("ready-mcp-mark: MCP draft true with no ready pass is allowed", "allow", RPM_NO_PASS,
        owner="y", repo="x", pullNumber=12, draft=True)
rpm_mcp("ready-mcp-mark: an MCP body-only update with no ready pass is allowed", "allow", RPM_NO_PASS,
        owner="y", repo="x", pullNumber=12, body="Updated the description only.")
# Allowed: the draft step's own Record-claim stop follows its pass on the claim head, so the pass stands for that head.
rpm_mcp("ready-mcp-mark: MCP draft false after a ready pass then the Record-claim stop on the claim head is allowed", "allow",
        RPM_CLAIM_PASS, fake=GHREADY_CLAIM, owner="y", repo="x", pullNumber=12, draft=False)
# F1. `merge <pr> --confirm` on a draft runs the same ready checks, then the records step, and prints the same pass line,
# so its pass on the current head stands. --fast-checks prints that line too, but it builds no records page, so it stands for no mark.
rpm_mcp("ready-mcp-mark: MCP draft false after a confirm pass on the current head is allowed", "allow", RPM_CONFIRM_PASS,
        owner="y", repo="x", pullNumber=12, draft=False)
rpm_mcp("ready-mcp-mark: MCP draft false after a confirm pass on an older head is refused", "deny", RPM_CONFIRM_OLD,
        carries=RPM_REMEDY, lacks=RPM_TARGET_LACKS, owner="y", repo="x", pullNumber=12, draft=False)
rpm_mcp("ready-mcp-mark: MCP draft false after --fast-checks passed on the current head is refused", "deny", RPM_FAST_PASS,
        carries=RPM_REMEDY, lacks=RPM_TARGET_LACKS, owner="y", repo="x", pullNumber=12, draft=False)
# F2. A repo with no merge.readyChecks prints no pass line. Its ready run prints the no-checks line and the records line instead,
# and that run stands for the head its records line names. The older-head control holds the head tie in this route too.
rpm_mcp("ready-mcp-mark: MCP draft false after a ready run in a repo with no ready checks, on the current head, is allowed", "allow",
        RPM_NOCHECKS_PASS, owner="y", repo="x", pullNumber=12, draft=False)
rpm_mcp("ready-mcp-mark: MCP draft false after a ready run with no ready checks, on an older head, is refused", "deny",
        RPM_NOCHECKS_OLD, carries=RPM_REMEDY, lacks=RPM_TARGET_LACKS, owner="y", repo="x", pullNumber=12, draft=False)
# F3. A dev-base head that lacks the dev tip: the pass names the sha of its dry merge, not the head. The dry-merge line ties that sha to
# the head. The control's deny names this rule, which shows records-page-ready passes this fixture (the dev base skips the page).
rpm_mcp("ready-mcp-mark: MCP draft false after a dry-merge pass for this head is allowed", "allow", RPM_DRY_PASS,
        fake=GHREADY_DEV_BEHIND, cwd=RPR_DEV_BEHIND_CLONE, owner="y", repo="x", pullNumber=12, draft=False)
rpm_mcp("ready-mcp-mark: MCP draft false after a dry-merge pass for an older head is refused", "deny", RPM_DRY_OLD,
        fake=GHREADY_DEV_BEHIND, cwd=RPR_DEV_BEHIND_CLONE, carries=RPM_REMEDY, lacks=RPM_TARGET_LACKS,
        owner="y", repo="x", pullNumber=12, draft=False)
# I1. A ready run on a base that is not the default, in a repo with no ready checks, has no worktree, so the unchecked line is the
# only line that names its head. The run stands for the head that line names. Green on the built guard: it pins that line.
rpm_mcp("ready-mcp-mark: MCP draft false after an unchecked ready run on a base that is not the default is allowed", "allow",
        RPM_UNCHECKED_PASS, fake=GHREADY_DEV_BEHIND, owner="y", repo="x", pullNumber=12, draft=False)
rpm_mcp("ready-mcp-mark: MCP draft false after an unchecked ready run on an older head is refused", "deny", RPM_UNCHECKED_OLD,
        fake=GHREADY_DEV_BEHIND, carries=RPM_REMEDY, lacks=RPM_TARGET_LACKS, owner="y", repo="x", pullNumber=12, draft=False)
# I3. A ready run that stops on a Record-claim head, in a repo with no ready checks, names that head in its stop line. The stop's remedy
# marks the head ready by hand, so the mark after it stands for that head. Red on the built guard: it reads no line of the stop.
rpm_mcp("ready-mcp-mark: MCP draft false after a Record-claim stop with no ready checks, on the claim head, is allowed", "allow",
        RPM_CLAIM_STOP, fake=GHREADY_CLAIM, owner="y", repo="x", pullNumber=12, draft=False)
rpm_mcp("ready-mcp-mark: MCP draft false after a Record-claim stop with no ready checks, naming an older head, is refused", "deny",
        RPM_CLAIM_STOP_OLD, fake=GHREADY_CLAIM, carries=RPM_REMEDY, lacks=RPM_TARGET_LACKS, owner="y", repo="x", pullNumber=12, draft=False)
# W1. A wrapper script (a call with no ready flag in its text) stands for the pass line its own result holds, as a ready run does. Its control is the
# same call on an older head, which is refused. Red on the old code: the old guard reads no pass from a call without a ready flag.
rpm_mcp("ready-mcp-mark: MCP draft false after a foreground wrapper-script pass on the current head is allowed", "allow", RPM_SCRIPT_PASS,
        owner="y", repo="x", pullNumber=12, draft=False)
rpm_mcp("ready-mcp-mark: MCP draft false after a foreground wrapper-script pass on an older head is refused", "deny", RPM_SCRIPT_OLD,
        carries=RPM_REMEDY, lacks=RPM_TARGET_LACKS, owner="y", repo="x", pullNumber=12, draft=False)
# W2. A call whose own text holds a ready line counts for nothing: an echoed or pasted line is typed text, not the merge tool's output. Its control is W1.
rpm_mcp("ready-mcp-mark: MCP draft false after a wrapper-script pass echoed in its own call text is refused", "deny", RPM_SCRIPT_ECHO,
        carries=RPM_REMEDY, lacks=RPM_TARGET_LACKS, owner="y", repo="x", pullNumber=12, draft=False)
# W3. An agent's scripts are not read this way. Its control is the agent's own ready run on the current head, which is allowed (A1 below).
rpm_mcp("ready-mcp-mark: MCP draft false after an agent this session spawned ran a wrapper-script pass is refused", "deny", RPM_SCRIPT_AGENT,
        carries=RPM_REMEDY, lacks=RPM_TARGET_LACKS, owner="y", repo="x", pullNumber=12, draft=False)
# B1. A background ready run's pass reaches the guard through the session's own read of its output file, a Read of the path or a Bash
# cat of it, or through a completed notice that names the file. Each shows the pass for the run's head. Each case pins that such a read counts.
rpm_mcp("ready-mcp-mark: MCP draft false after a background ready pass read by Read is allowed", "allow", RPM_BG_READ,
        owner="y", repo="x", pullNumber=12, draft=False)
rpm_mcp("ready-mcp-mark: MCP draft false after a background ready pass read by a Bash cat is allowed", "allow", RPM_BG_CAT,
        owner="y", repo="x", pullNumber=12, draft=False)
# B2. Controls: each case is refused, and must stay refused. Each pins one way a background run could pass for a ready pass by
# mistake. The never-read case's output file holds the pass on disk, so a guard that opened the file without a completed notice would allow it.
rpm_mcp("ready-mcp-mark: MCP draft false after a background ready pass read on an older head is refused", "deny", RPM_BG_OLD,
        carries=RPM_REMEDY, lacks=RPM_TARGET_LACKS, owner="y", repo="x", pullNumber=12, draft=False)
rpm_mcp("ready-mcp-mark: MCP draft false after a background ready run whose output was never read is refused", "deny", RPM_BG_NEVER,
        carries=RPM_REMEDY, lacks=RPM_TARGET_LACKS, owner="y", repo="x", pullNumber=12, draft=False)
rpm_mcp("ready-mcp-mark: MCP draft false after a background ready run whose read output is a failed check is refused", "deny", RPM_BG_FAILED,
        carries=RPM_REMEDY, lacks=RPM_TARGET_LACKS, owner="y", repo="x", pullNumber=12, draft=False)
# A background wrapper script (no ready flag in its call) stands for the pass its output file holds, once the transcript reads that file, as a ready run does.
rpm_mcp("ready-mcp-mark: MCP draft false after a read of a background wrapper-script pass is allowed", "allow", RPM_BG_OTHER,
        owner="y", repo="x", pullNumber=12, draft=False)
rpm_mcp("ready-mcp-mark: MCP draft false after a read of a background --fast-checks run is refused", "deny", RPM_BG_FAST,
        carries=RPM_REMEDY, lacks=RPM_TARGET_LACKS, owner="y", repo="x", pullNumber=12, draft=False)
# A completed notice with no read of its output is allowed: the notice names the output file, the guard reads that file, and the file holds
# the pass on the current head.
rpm_mcp("ready-mcp-mark: MCP draft false after a background ready pass completed with a notice, and no read of its output, is allowed", "allow",
        RPM_BG_NOTICE, owner="y", repo="x", pullNumber=12, draft=False)
# A completed notice for a background wrapper script (no ready flag in its call) counts for the pass its output file holds (ruling 23:24 CST Dec 12, 2026).
rpm_mcp("ready-mcp-mark: MCP draft false after a completed notice for a background wrapper-script pass is allowed", "allow", RPM_BG_NOTICE_UNSTARTED,
        owner="y", repo="x", pullNumber=12, draft=False)
# The notice controls. A completed notice counts for the run its output file belongs to. Each differs from the allowed notice case in one field.
rpm_mcp("ready-mcp-mark: MCP draft false after a completed notice whose ready run passed on an older head is refused", "deny", RPM_BG_NOTICE_OLD,
        carries=RPM_REMEDY, lacks=RPM_TARGET_LACKS, owner="y", repo="x", pullNumber=12, draft=False)
rpm_mcp("ready-mcp-mark: MCP draft false after a completed notice for an output no call of this session started is refused", "deny",
        RPM_BG_NOTICE_NOSTART, carries=RPM_REMEDY, lacks=RPM_TARGET_LACKS, owner="y", repo="x", pullNumber=12, draft=False)
rpm_mcp("ready-mcp-mark: MCP draft false after a notice that says the ready run failed is refused", "deny", RPM_BG_NOTICE_FAILED,
        carries=RPM_REMEDY, lacks=RPM_TARGET_LACKS, owner="y", repo="x", pullNumber=12, draft=False)
rpm_mcp("ready-mcp-mark: MCP draft false after a completed notice whose output holds no pass line is refused", "deny", RPM_BG_NOTICE_NOPASS,
        carries=RPM_REMEDY, lacks=RPM_TARGET_LACKS, owner="y", repo="x", pullNumber=12, draft=False)
# Agent runs (ruling 11:01 CST Nov 30, 2026). A1 is allowed: an agent this session spawned ran a ready run that passed on the current head.
# A2 to A4 are refused. Each differs from A1 in one field: the head, the spawn, or the folder the agent file sits in.
rpm_mcp("ready-mcp-mark: MCP draft false after a ready pass that an agent this session spawned ran, on the current head, is allowed", "allow",
        RPM_AGENT_PASS, owner="y", repo="x", pullNumber=12, draft=False)
rpm_mcp("ready-mcp-mark: MCP draft false after an agent this session spawned passed on an older head is refused", "deny", RPM_AGENT_OLD,
        carries=RPM_REMEDY, lacks=RPM_TARGET_LACKS, owner="y", repo="x", pullNumber=12, draft=False)
rpm_mcp("ready-mcp-mark: MCP draft false with a pass in an agent file this session never spawned is refused", "deny", RPM_AGENT_STRAY,
        carries=RPM_REMEDY, lacks=RPM_TARGET_LACKS, owner="y", repo="x", pullNumber=12, draft=False)
rpm_mcp("ready-mcp-mark: MCP draft false after an agent this session spawned, whose file sits in another session's folder, is refused", "deny",
        RPM_AGENT_FOREIGN, carries=RPM_REMEDY, lacks=RPM_TARGET_LACKS, owner="y", repo="x", pullNumber=12, draft=False)
# X1. Green control. The pass line names a head sha and no pull request, and main matches a pass by that sha alone (the note
# ready-mark-pass-matched-by-sha records this match). This control pins that sha-alone allow, so this step does not tighten
# the match. A PR-number tie is a separate ruling, not pinned here.
rpm_mcp("ready-mcp-mark: MCP draft false after a ready pass from another pull request's run, on this head, is allowed (sha match)", "allow",
        RPM_OTHER_PR, owner="y", repo="x", pullNumber=12, draft=False)
# A foreground ready call (no run_in_background) whose result names an output file. Its toolUseResult carries no backgroundTaskId,
# so the path is no start result of a background job, and a read of that file does not count. Green on the built guard and on the fix.
rpm_mcp("ready-mcp-mark: MCP draft false after a read of an output file that a foreground ready result names, with no backgroundTaskId, is refused",
        "deny", RPM_FG_PATH, carries=RPM_REMEDY, lacks=RPM_TARGET_LACKS, owner="y", repo="x", pullNumber=12, draft=False)
# A ready run the harness moved to the background after its timeout: no run_in_background key, but its result names the output file and
# its toolUseResult carries the job ID. The output file is that job's, so the read of it shows the pass. Red on the built guard, which
# counts an output file only for a call that set run_in_background.
rpm_mcp("ready-mcp-mark: MCP draft false after a read of the output of a ready run the timeout moved to the background, on the current head, is allowed",
        "allow", RPM_MOVED_PASS, owner="y", repo="x", pullNumber=12, draft=False)
# Remedy text. The background run's output file is never read, so the verdict is refuse, and the refusal names that file and says to Read
# it once the run finishes, then repeat the call. The verdict is the same as before this text changed.
rpm_mcp("ready-mcp-mark: MCP draft false after a background ready run whose output is never read names that file for a Read and a repeat",
        "deny", RPM_BG_NEVER, carries=RPM_REMEDY + (_rpm_bg_output("bgnever"), "Read that output file once the run finishes",
                                                    "then repeat the call"),
        lacks=RPM_TARGET_LACKS, owner="y", repo="x", pullNumber=12, draft=False)
# Controls, each refused with today's remedy and no output file. A path already read with a pass is allowed as today: the case
# "background ready pass read by Read is allowed" above pins that verdict, so it is not repeated here.
rpm_mcp("ready-mcp-mark: MCP draft false with no background start keeps today's remedy and names no output file", "deny", RPM_NO_PASS,
        carries=RPM_REMEDY, lacks=("Read that output file",) + RPM_TARGET_LACKS, owner="y", repo="x", pullNumber=12, draft=False)
rpm_mcp("ready-mcp-mark: MCP draft false after a background start for another pull request keeps today's remedy and names no output file",
        "deny", RM_OTHER_PR, carries=RPM_REMEDY, lacks=(_rpm_bg_output("rmother"), "Read that output file") + RPM_TARGET_LACKS,
        owner="y", repo="x", pullNumber=12, draft=False)
rpm_mcp("ready-mcp-mark: MCP draft false after a background run whose output was read without a pass keeps today's remedy and no Read remedy",
        "deny", RM_READ_NOPASS, carries=RPM_REMEDY,
        lacks=(_rpm_bg_output("bgpartial"), "Read that output file", "then repeat the call") + RPM_TARGET_LACKS,
        owner="y", repo="x", pullNumber=12, draft=False)
# A background job with no ready flag in its call names #12 but is no ready run. Its refusal names no output file and no note for a ready run
# of this session. Red on the code that counts every background shell call as a ready run's output and words a note for it.
rpm_mcp("ready-mcp-mark: MCP draft false after a background gh pr checks run on #12 with no ready flag names no output file or ready-run note",
        "deny", RM_WATCH_SAME_PR, carries=RPM_REMEDY,
        lacks=(_rpm_bg_output("rmwatch"), "Read that output file", "wrote its output to") + RPM_TARGET_LACKS,
        owner="y", repo="x", pullNumber=12, draft=False)
# R1. The refusal's remedy text. It tells the session to run the ready pass as its own command, then to repeat the refused call as a separate
# command. For a background run still going (no completed notice yet, output unread), it says to wait for its completion notice or to Read its
# output file before the mark. All parts are asserted on the printed reason. The remedy never names the forbidden mark, so lacks keeps
# RPM_TARGET_LACKS. Requested by the coordinator (Sim Manager, 19:00 CST Dec 1, 2026; the OFCI report, a lane worker that hit it at 23:45 CST
# Nov 30, 2026). Part (b) already holds on main through the Read remedy, so the red is the first part.
rpm_mcp("ready-mcp-mark: MCP draft false on a background run still going tells the session to run the ready pass as its own command, then repeat the call",
        "deny", RPM_BG_NEVER, carries=("its own command", "as a separate command", ("completion notice", "Read that output file")),
        lacks=RPM_TARGET_LACKS, owner="y", repo="x", pullNumber=12, draft=False)
# A5. A ready pass that an agent this session spawned ran sits before the last read cap of the agent's file, and the file ends in more filler
# than the cap. The guard reads only the cap's bytes from the end, so it sees no pass and refuses the mark. The file is built lazily.
rpm_mcp("ready-mcp-mark: MCP draft false after a ready pass of an agent this session spawned, sitting before the read cap of its file, is refused",
        "deny", RPM_AGENT_TAIL, carries=RPM_REMEDY, lacks=RPM_TARGET_LACKS, owner="y", repo="x", pullNumber=12, draft=False)
