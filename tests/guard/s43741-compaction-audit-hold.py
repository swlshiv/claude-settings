# section 43741
FAMILY = "compaction-audit"
# The audit hold (decision precompact-handoff, item 16). An Audit: spawn no longer clears the audit flag at once: it marks
# the flag `sent`, and the flag stays on disk while the audit agent runs. The next call reads the spawn's own transcript
# record (the newest Audit: spawn after the last compact_boundary). A reply, or a terminal notice for the spawn's own
# background agent clears the flag and sets the rewrite flag. A spawn that still runs holds every call but the helper
# command, the disk cleanup and another Audit: spawn, and the refusal tells the session to end its turn. A spawn that was
# denied owes the audit again. There is no release by time (decision precompact-handoff, item 21): an agent silent for
# AUDIT_SILENCE_SECONDS (600 s, from the later of its spawn and its own transcript's mtime), an unreadable session
# transcript and a TaskStop of the audit agent write `paused`, and so does a failed, killed or stopped end notice with no
# reply; a notice after a TaskStop does not clear that pause. A later Audit: spawn that reports does not clear a stop or a
# failed end either: the pause holds through it. A restart reaches the hold only through a restart notice in
# the transcript that names the agent (`are now stopped`, then `(task <id>)`). No SessionStart entry that runs --reorient
# matches `resume` (settings.json). A paused flag refuses every call and names the owner's `override compaction-audit`.
# No path ends a pause: no PostCompact, SessionEnd, sweep or restart clears it, and the override lifts only the next
# refusal, once; the flag still reads `paused`, so the call after it is refused again. The guard's matcher (settings.json)
# holds no TaskStop, CronCreate or ScheduleWakeup, so no case pins
# the guard passing one of them; a check-in's wake still runs a Stop, which pauses a still-silent agent (owner's page item
# 1146). The cases below read the flag file's text, `paused`, not the constant's name, so a missing name is never their red.
# The cases run the real guard as a subprocess (ca_call), and reread_check's --stop and its file hooks (ca_hook, ca_stop).
# Every case runs on a synthetic clock: LOCAL_TIME_NOW, which local_time.clock() reads. Each case's first step asserts that
# the flag holds right after the spawn (ah_spawn_held): a guard that clears the flag in the spawn's own call fails it.
# Helpers: ca_copy, ca_config, ca_owed, ca_call, ca_hook, ca_crash_line, CA_* (section 43700); _decision, ov_want (35642,
# 36421); hu_config (37949); _hu_reread (37949); cd_call, CD_FULL, CD_SWEEP (43721); fg_restart_reminder (43502).
AH_RULE = "compaction-audit"
AH_NOW = "2026-11-30T18:00:00+00:00"        # LOCAL_TIME_NOW for every case
AH_BASE = datetime(2026, 11, 30, 18, 0, 0)  # the same instant, naive, as the transcript stamps are cut from it
AH_RUNNING = 1                              # minutes before AH_NOW: a spawn well inside the hold cap
AH_OLD = 240                                # minutes before AH_NOW: a spawn past any hold cap
AH_AGENT = "a7f3c9e10b2d4e58"               # a background agent's id, as the launch result names it
AH_HELD = "is still running"                # words only the held refusal has (guard_handoff.COMPACTION_AUDIT_HELD_REASON)
AH_REPLY = "MISSING\n- `#40001` open PR with no line in the handoff\nDONE\n- `#40002` merged\n"
AH_HANDOFF = "\n".join(["# Handoff", "", "## Goal", "Fix the handoff after the audit.", "", "## Open",
                        "- `#40002` line", "- `#40003` line", ""])
AH_PAUSED = "paused"                        # the audit flag's text once the hold pauses (decision precompact-handoff, item 21)
AH_OVERRIDE = "override compaction-audit"   # the owner's typed words that lift a refusal of the rule, as a refusal names them
AH_QUIET = 9                                # minutes of audit-agent silence: under the 600 s limit, so the hold holds
AH_SILENT = 11                              # minutes of audit-agent silence: past the 600 s limit, so the hold pauses


def ah_timed(check):
    """The case under the synthetic clock: LOCAL_TIME_NOW is AH_NOW for the whole case, and restored after it."""
    def run():
        saved = os.environ.get("LOCAL_TIME_NOW")
        os.environ["LOCAL_TIME_NOW"] = AH_NOW
        try:
            return check()
        finally:
            if saved is None:
                os.environ.pop("LOCAL_TIME_NOW", None)
            else:
                os.environ["LOCAL_TIME_NOW"] = saved
    run.__name__ = check.__name__
    return run


def ah_when(minutes_before):
    """A transcript timestamp, `minutes_before` minutes before AH_NOW, in the form the harness writes."""
    return (AH_BASE - timedelta(minutes=minutes_before)).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def ah_line(kind, blocks, minutes, **extra):
    line = {"type": kind, "message": {"content": blocks}, "timestamp": ah_when(minutes)}
    line.update(extra)
    return json.dumps(line)


def ah_spawn(tu, minutes, tool_input=CA_AUDIT):
    return ah_line("assistant", [{"type": "tool_use", "id": tu, "name": "Agent", "input": tool_input}], minutes)


def ah_result(tu, text, minutes):
    return ah_line("user", [{"type": "tool_result", "tool_use_id": tu, "content": text}], minutes)


def ah_error(tu, text, minutes):
    return ah_line("user", [{"type": "tool_result", "tool_use_id": tu, "content": text, "is_error": True}], minutes)


def ah_launch(tu, agent, minutes):
    """The launch result of a background agent: it names the agent id and says the agent is async."""
    block = {"type": "tool_result", "tool_use_id": tu, "content": "Async agent launched. agentId: " + agent}
    return ah_line("user", [block], minutes, toolUseResult={"isAsync": True, "agentId": agent})


def ah_notice(agent, minutes):
    """The terminal notice of a background agent, with no reply text."""
    note = "<task-notification>\n<task-id>%s</task-id>\n<status>completed</status>\n</task-notification>" % agent
    return ah_line("user", [{"type": "text", "text": note}], minutes)


def ah_boundary(minutes):
    return json.dumps({"type": "system", "subtype": "compact_boundary", "timestamp": ah_when(minutes)})


def ah_write_transcript(folder, lines):
    write(os.path.join(folder, CA_TRANSCRIPT), "\n".join(lines) + "\n")


def ah_setup(name, lines=None, folder=None):
    """The owed state for one case: PostCompact and the handoff Read, with the session's transcript written into the
    call's folder (none when `lines` is None, which leaves the transcript unreadable). -> (folder, cfg, where, flag, why)."""
    folder = folder or ca_copy("intact", drop_layout=False)
    cfg = ca_config(name + "-cfg", None)
    where = os.path.join(ROOT, "audit-hold", name)
    os.makedirs(where, exist_ok=True)
    if lines is not None:
        ah_write_transcript(where, lines)
    flag, why = ca_owed(folder, cfg)
    return folder, cfg, where, flag, why


def ah_paths(cfg):
    """The session's flag, state and handoff paths under the config folder (the one home: precompact_handoff)."""
    with hu_config(cfg):
        return {"audit": ph.audit_flag_path(CA_SID), "rewrite": ph.rewrite_flag_path(CA_SID),
                "reread": ph.reread_flag_path(CA_SID), "state": ph.state_path(CA_SID),
                "handoff": ph.handoff_path(CA_SID)}


def ah_call(folder, cfg, where, tool, tool_input, agent_id=None, transcript=CA_TRANSCRIPT):
    """(decision, reason) of one call through the copy's guard, as the main session makes it."""
    return _decision(ca_call(folder, cfg, tool, tool_input, where, agent_id, transcript))


def ah_stop(folder, cfg, where, active=False):
    """One Stop through the copy's reread_check.py, run from the session's folder. -> the process."""
    body = {"session_id": CA_SID, "hook_event_name": "Stop", "stop_hook_active": active, "cwd": where,
            "transcript_path": CA_TRANSCRIPT}
    return subprocess.run([sys.executable, os.path.join(folder, "hooks", "reread_check.py"), "--stop"],
                          input=json.dumps(body), capture_output=True, text=True, env=ca_env(cfg), timeout=120,
                          cwd=where)


def ah_stop_block(proc):
    """(blocked, reason) of one Stop run: a block carries its decision and reason; a quiet Stop prints nothing."""
    out = (proc.stdout or "").strip()
    if not out:
        return False, ""
    try:
        block = json.loads(out)
        return block.get("decision") == "block", str(block.get("reason", ""))
    except ValueError:
        return False, "unparsable: " + out[:120]


def ah_spawn_held(folder, cfg, where, flag):
    """The Audit: spawn of a case. It is let through, and the audit flag is still on disk after it: the hold. -> why."""
    spawn = ah_call(folder, cfg, where, "Agent", CA_AUDIT)
    why = ov_want(spawn[0], spawn[1], "allow", AH_RULE)
    if why:
        return "the Audit: spawn was not let through while the audit is owed: %s" % why
    if not os.path.isfile(flag):
        return "the Audit: spawn cleared the audit flag at once, so the audit does not hold while its agent runs"
    return ""


def ah_held_refusal(folder, cfg, where):
    """A Bash call while the spawn runs is refused by compaction-audit, and the refusal says to end the turn. -> why."""
    got = ah_call(folder, cfg, where, "Bash", CA_BASH)
    why = ov_want(got[0], got[1], "deny", AH_RULE)
    if why:
        return "a Bash call while the audit agent runs: %s" % why
    if AH_HELD not in got[1].lower():
        return "the refusal of a Bash call while the audit agent runs does not say it %s: %s" % (AH_HELD, got[1][:120])
    return ""


# The owed text: a background agent and a foreground one each get the act that is true for it (step 3 of the handoff
# prompt). The spawn does not free the session, so the text never says it does.
AH_OWED_BACKGROUND = ("in the background, end your turn", "wakes you")
AH_OWED_FOREGROUND = ("already in the result", "rewrite the handoff from it now")
AH_OWED_FALSE = ("clears this check", "repeat the call")


def ah_owed_words(reason, want, what):
    """"" when the owed text `reason` holds each part of `want` and neither false sentence. -> why."""
    low = reason.lower()
    for part in AH_OWED_FALSE:
        if part in low:
            return "%s still says %r" % (what, part)
    for part in want:
        if part not in low:
            return "%s does not say %r: %s" % (what, part, reason[-300:])
    return ""


def ah_owed_refusal(folder, cfg, where, want):
    """A Bash call while the audit is owed: refused, and its text holds `want`. -> why."""
    got = ah_call(folder, cfg, where, "Bash", CA_BASH)
    return ov_want(got[0], got[1], "deny", AH_RULE) or ah_owed_words(got[1], want, "the owed refusal")


def ah_mtime(path, minutes_before):
    """Set `path`'s mtime to `minutes_before` minutes before AH_NOW: the silence reads the synthetic clock, never the real one."""
    stamp = (AH_BASE.replace(tzinfo=timezone.utc) - timedelta(minutes=minutes_before)).timestamp()
    os.utime(path, (stamp, stamp))


def ah_agent_file(where):
    """The audit agent's own transcript, where the harness writes it beside the session's (own_session.agent_transcript_path)."""
    return os.path.join(where, CA_TRANSCRIPT[:-len(".jsonl")], "subagents", "agent-%s.jsonl" % AH_AGENT)


def ah_agent_setup(name, spawn_minutes, agent_minutes):
    """A background Audit: spawn `spawn_minutes` before AH_NOW, whose agent's own transcript was last written `agent_minutes`
    before AH_NOW. The session's transcript is written now, so only the agent's file can make the agent silent.
    -> (folder, cfg, where, flag, why)."""
    lines = [ah_spawn("t1", spawn_minutes), ah_launch("t1", AH_AGENT, spawn_minutes)]
    folder, cfg, where, flag, why = ah_setup(name, lines)
    if why:
        return folder, cfg, where, flag, why
    agent = ah_agent_file(where)
    write(agent, json.dumps({"type": "assistant", "timestamp": ah_when(agent_minutes)}) + "\n")
    ah_mtime(agent, agent_minutes)
    ah_mtime(os.path.join(where, CA_TRANSCRIPT), 0)
    return folder, cfg, where, flag, ""


def ah_flag_text(flag):
    """The audit flag's text, stripped; "" when the file is gone or cannot be read."""
    try:
        with open(flag, encoding="utf-8") as handle:
            return handle.read().strip()
    except OSError:
        return ""


def ah_stop_message(proc):
    """The systemMessage of one Stop run, or "" for a quiet Stop. An unparsable print reads as its own text."""
    out = (proc.stdout or "").strip()
    if not out:
        return ""
    try:
        return str(json.loads(out).get("systemMessage", ""))
    except (ValueError, AttributeError):
        return "unparsable: " + out[:120]


def ah_paused(folder, cfg, where, flag):
    """The pause as the owner meets it. A Bash call is refused by compaction-audit and the refusal names the owner's
    override; the flag reads `paused`; an Audit: respawn and the helper command are refused too; Stop prints a systemMessage
    that names the override. The Bash call comes first: a silence is judged on a call, so the flag is read after it. -> why."""
    got = ah_call(folder, cfg, where, "Bash", CA_BASH)
    why = ov_want(got[0], got[1], "deny", AH_RULE)
    if why:
        return "a Bash call while paused: %s" % why
    if AH_OVERRIDE not in got[1]:
        return "the paused refusal does not name %r: %s" % (AH_OVERRIDE, got[1][:120])
    text = ah_flag_text(flag)
    if text != AH_PAUSED:
        return "the audit flag reads %r, want %r" % (text, AH_PAUSED)
    got = ah_call(folder, cfg, where, "Agent", CA_AUDIT)
    why = ov_want(got[0], got[1], "deny", AH_RULE)
    if why:
        return "an Audit: respawn while paused: %s" % why
    helper = 'python3 "%s" --audit-brief --handoff "%s"' % (os.path.join(folder, "hooks", "swlshiv_precompaction.py"),
                                                           ah_paths(cfg)["handoff"])
    got = ah_call(folder, cfg, where, "Bash", {"command": helper})
    why = ov_want(got[0], got[1], "deny", AH_RULE)
    if why:
        return "the audit-brief command while paused: %s" % why
    message = ah_stop_message(ah_stop(folder, cfg, where))
    if AH_OVERRIDE not in message:
        return "Stop while paused prints no systemMessage that names %r: %r" % (AH_OVERRIDE, message[:120])
    return ""


def ah_stop_lines(agent, tu, minutes):
    """The session's TaskStop of a background agent, as the transcript holds it: the call, then the result the harness writes
    (a JSON message, the shape hooks/test_stall_watch_stop.py writes and stall_watch.STOPPED reads)."""
    call = ah_line("assistant", [{"type": "tool_use", "id": tu, "name": "TaskStop", "input": {"task_id": agent}}], minutes)
    body = json.dumps({"message": "Successfully stopped task: " + agent, "task_id": agent})
    return [call, ah_result(tu, body, minutes)]


def ah_hook(folder, script, body, cfg, where, args):
    """One run of a hook script of the copy from `where`, with the payload on stdin. -> the process."""
    return subprocess.run([sys.executable, os.path.join(folder, "hooks", script)] + args, input=json.dumps(body),
                          capture_output=True, text=True, env=ca_env(cfg), timeout=120, cwd=where)


def ah_reorient(folder, cfg, where, source="resume"):
    """SessionStart from a restart (source `resume`), through swlshiv_precompaction --reorient. -> the process."""
    body = {"session_id": CA_SID, "hook_event_name": "SessionStart", "source": source, "cwd": where}
    return ah_hook(folder, "swlshiv_precompaction.py", body, cfg, where, ["--reorient"])


def ah_session_end(folder, cfg, where):
    """SessionEnd with reason `clear`, through swlshiv_precompaction --session-end. -> the process."""
    body = {"session_id": CA_SID, "hook_event_name": "SessionEnd", "reason": "clear", "cwd": where}
    return ah_hook(folder, "swlshiv_precompaction.py", body, cfg, where, ["--session-end"])


def ah_write_paused(cfg):
    """The pause, as the hold writes it: the audit flag reads `paused`. A setup for the cases that keep a pause, so no
    case depends on the silence path to reach it."""
    write(ah_paths(cfg)["audit"], AH_PAUSED)
    return ah_paths(cfg)["audit"]


def ah_opened(folder, cfg, where, flag):
    """After the spawn's agent has ended (a report, a notice, an old spawn or an unreadable record), the next Bash call is
    allowed, the audit flag is gone and the rewrite flag is set. -> why."""
    got = ah_call(folder, cfg, where, "Bash", CA_BASH)
    why = ov_want(got[0], got[1], "allow", AH_RULE)
    if why:
        return "the call after the audit agent ended was not allowed: %s" % why
    if os.path.isfile(flag):
        return "the call after the audit agent ended was allowed, but the audit flag is still on disk"
    if not os.path.isfile(ah_paths(cfg)["rewrite"]):
        return "the audit flag cleared, but the rewrite flag was not set"
    return ""


def ah_read_whole(folder, cfg, handoff, offset=None, limit=None):
    """A Read of the handoff through reread_check's --pre-read. -> the process."""
    tool_input = {"file_path": handoff}
    if offset is not None:
        tool_input["offset"] = offset
        tool_input["limit"] = limit
    return ca_hook(folder, "--pre-read", {"session_id": CA_SID, "tool_name": "Read", "tool_input": tool_input}, cfg)


def ah_rewrite_flow(name, lines, folder=None):
    """The audit reported, the next call cleared the hold, and the session wrote its handoff. -> (folder, cfg, where,
    handoff, why); the read flag is checked by the caller. `folder` is a guard copy (default: the intact copy)."""
    folder, cfg, where, flag, why = ah_setup(name, lines, folder)
    if why:
        return None, None, None, None, why
    why = ah_spawn_held(folder, cfg, where, flag)
    if why:
        return None, None, None, None, why
    ah_write_transcript(where, lines + [ah_result("t1", AH_REPLY, AH_RUNNING)])
    got = ah_call(folder, cfg, where, "Bash", CA_BASH)
    why = ov_want(got[0], got[1], "allow", AH_RULE)
    if why:
        return None, None, None, None, "the call after the report was not allowed: %s" % why
    handoff = ah_paths(cfg)["handoff"]
    wrote = ah_call(folder, cfg, where, "Write", {"file_path": handoff, "content": AH_HANDOFF})
    why = ov_want(wrote[0], wrote[1], "allow", AH_RULE)
    if why:
        return None, None, None, None, "the session's rewrite of its handoff after the report was refused: %s" % why
    write(handoff, AH_HANDOFF)   # the guard judges the Write and writes nothing: the rewrite lands on disk here
    return folder, cfg, where, handoff, ""


def ah_crash_copy():
    """A copy of the hooks in which judge() raises on a Write, so the guard fails open on the session's rewrite."""
    folder = ca_copy("ah-crash", drop_layout=False)
    path = os.path.join(folder, "hooks", "guard.py")
    with open(path, encoding="utf-8") as handle:
        text = handle.read()
    marker = "def judge(payload) -> None:\n"
    if "injected: a Write crashes" not in text:
        if text.count(marker) != 1:
            return None, "setup: judge() is not found once in the guard copy"
        text = text.replace(marker, marker + "    if payload.get('tool_name') == 'Write':\n"
                                             "        raise RuntimeError('injected: a Write crashes')\n")
        write(path, text)
    return folder, ""


# Calls that only read: they pass while the audit agent runs (decision precompact-handoff, item 21). "{h}" is the handoff.
AH_READ_COMMANDS = (
    "git status", "git -C d log --oneline", "git log 2>&1 | head -5", "git diff", "git show HEAD", "git ls-files",
    "git rev-parse HEAD", 'cat "{h}"', "ls -la | grep x", "cd /tmp && ls", "rg x . 2>/dev/null", "find . -name x",
    "ls | wc -l", "ls >/dev/null", "head -5 f; tail -5 f", "ls\ncat f", "gh api repos/o/r/pulls/1",
    # a metacharacter or a comment opener inside quotes is text
    "grep 'a > b (c) & d' f", 'grep "/*" f', "grep '//' f", 'grep "#" f', 'grep "Don\'t" f', "grep 'a\nb' f",
    "grep '$x `y`' f",
)
AH_PAGE_READ = {"action": "get", "url": "https://claude.ai/artifact/X", "collection": "items", "doc_id": "a"}

# Calls that write, send, merge or spawn, and calls the read check cannot know to be reads: all stay refused.
AH_HELD_COMMANDS = (
    "echo hi",
    # a redirect to a file, the glued input-and-output forms included
    "ls > f", "cat a >> f", "ls <> f", "cat <a>b", "cat < a>b", "head <in>>out", "ls <&0>f", "ls 2>&1x",
    "ls >/dev/null/../x",
    # a second command
    "ls; rm x", "ls\nrm x", "ls && git push", "ls | sh", "ls & rm x", "ls&rm x", "cat $(rm x)", "cat `rm x`",
    'cat "$(rm x)"', "cat <(rm x)", "cat =(rm x)", "cat <<E\n$(rm x)\nE", "ls\r rm x",
    # bash runs the second command: the # is part of a word
    "ls \\ #; touch P", "cat a\\ # b && git push", "ls \\;#; rm x",
    # an argument that makes a read command write or run
    "find . -delete", "find . -exec rm {} \\;", "find . -del\\\nete", "rg --pre sh x", "git diff --output=f",
    "git diff --outp=f", "git diff --ext-diff", "git log --textconv", "git -c x=y log",
    "GIT_EXTERNAL_DIFF=x git diff", "./cat x", "sh -c ls",
    # not known to be a read
    "git fetch", 'cat "$X"', "cat 'open", "gh api -X PUT repos/o/r/pulls/1/merge", "gh api repos/o/r -f a=b",
    "gh pr merge 1", "merge 1 --confirm",
)
AH_HELD_CALLS = (
    ("Bash", {"command": "git status", "run_in_background": True}),
    ("PowerShell", {"command": "git status"}),
    ("Write", {"file_path": "/tmp/ah-held-write", "content": "x"}),
    ("SendMessage", {"to": "main", "message": "x"}),
    ("mcp__github__merge_pull_request", {"owner": "o", "repo": "r", "pullNumber": 1}),
    ("Agent", dict(CA_NOT_AUDIT, subagent_type="builder")),   # read-only agents pass (owner's card 1468, 17:20 CST Dec 30, 2026)
    ("ArtifactData", dict(AH_PAGE_READ, action="set", data={"n": 1})),
    ("ArtifactData", dict(AH_PAGE_READ, out_dir="/tmp/ah-held-out")),
    ("ArtifactData", dict(AH_PAGE_READ, zz_unknown=1)),
    ("mcp__claude-artifacts__db_write", AH_PAGE_READ),
)


def ah_read_calls(cfg):
    """Every read call of a case, as (tool, input) pairs."""
    handoff = ah_paths(cfg)["handoff"]
    return [("Bash", {"command": command.replace("{h}", handoff)}) for command in AH_READ_COMMANDS] \
        + [("ArtifactData", dict(AH_PAGE_READ, action=action)) for action in ("get", "list", "query")]


def ah_each(folder, cfg, where, calls, want):
    """Each call of `calls` gets the decision `want` from the guard. -> why, naming the first call that does not."""
    for tool, tool_input in calls:
        got = ah_call(folder, cfg, where, tool, tool_input)
        why = ov_want(got[0], got[1], want, AH_RULE)
        if why:
            return "%s %r: %s" % (tool, tool_input, why)
    return ""


@ah_timed
def _ah_held_refuses_bash():
    """After an Audit: spawn whose agent runs, the flag holds and every write, send, merge, spawn and unknown call is
    refused: end your turn. A read is refused too while the audit is owed, and while the hold is paused."""
    folder, cfg, where, flag, why = ah_setup("held-bash", [ah_spawn("t1", AH_RUNNING)])
    if why:
        return False, why
    read = [("Bash", {"command": "git status"}), ("ArtifactData", AH_PAGE_READ)]
    why = ah_each(folder, cfg, where, read, "deny")
    if why:
        return False, "a read while the audit is owed: " + why
    why = ah_spawn_held(folder, cfg, where, flag) or ah_held_refusal(folder, cfg, where)
    if why:
        return False, why
    calls = [("Bash", {"command": command}) for command in AH_HELD_COMMANDS] + list(AH_HELD_CALLS)
    why = ah_each(folder, cfg, where, calls, "deny")
    if why:
        return False, "while the audit agent runs: " + why
    ah_write_paused(cfg)
    why = ah_each(folder, cfg, where, read, "deny")
    if why:
        return False, "a read while the hold is paused: " + why
    return True, "a running Audit: spawn holds the flag: each write, send, merge, spawn and unknown call is refused"


@ah_timed
def _ah_held_allows_read_helper_cleanup_respawn():
    """While the audit agent runs, a Read, a read-only shell command or page database read, the printed helper command,
    a disk cleanup and a second Audit: spawn all pass. The reads run first with no audit flag, the control that no other
    rule refuses one of them."""
    lines = [ah_spawn("t1", AH_RUNNING)]
    folder, cfg, where, flag, why = ah_setup("held-allows", lines)
    if why:
        return False, why
    ah_write_transcript(os.path.join(folder, "hooks"), lines)   # the cleanup probe reads the transcript from hooks/
    owed = ah_flag_text(flag)
    os.remove(flag)
    why = ah_each(folder, cfg, where, ah_read_calls(cfg), "allow")
    if why:
        return False, "the control, a read with no audit flag: " + why
    write(flag, owed)
    why = ah_spawn_held(folder, cfg, where, flag)
    if why:
        return False, why
    handoff = ah_paths(cfg)["handoff"]
    read = ah_call(folder, cfg, where, "Read", {"file_path": handoff})
    why = ov_want(read[0], read[1], "allow", AH_RULE)
    if why:
        return False, "a Read of the handoff while the audit agent runs was not allowed: %s" % why
    why = ah_each(folder, cfg, where, ah_read_calls(cfg), "allow")
    if why:
        return False, "a read while the audit agent runs was not allowed: " + why
    if not os.path.isfile(flag):
        return False, "a passed read cleared the hold"
    helper = 'python3 "%s" --audit-brief --handoff "%s"' % (os.path.join(folder, "hooks", "swlshiv_precompaction.py"), handoff)
    got = ah_call(folder, cfg, where, "Bash", {"command": helper})
    why = ov_want(got[0], got[1], "allow", AH_RULE)
    if why:
        return False, "the printed helper command while the audit agent runs was not allowed: %s" % why
    decision, reason, _side, why = cd_call(folder, cfg, CD_FULL, "Bash", {"command": CD_SWEEP}, "held-sweep")
    if why:
        return False, "setup: the disk cleanup probe: " + why
    why = ov_want(decision, reason, "allow", AH_RULE)
    if why:
        return False, "the disk cleanup while the audit agent runs was not allowed: %s" % why
    got = ah_call(folder, cfg, where, "Agent", CA_AUDIT)
    why = ov_want(got[0], got[1], "allow", AH_RULE)
    if why:
        return False, "a second Audit: spawn while the first runs was not allowed: %s" % why
    if not os.path.isfile(flag):
        return False, "the second Audit: spawn cleared the hold"
    return True, "while the audit agent runs, reads, the helper command, a disk cleanup and a second Audit: spawn pass"


@ah_timed
def _ah_report_clears_and_sets_rewrite():
    """RED: a reply in the transcript clears the hold on the next call: the call passes, the audit flag is gone and the
    rewrite flag is set."""
    lines = [ah_spawn("t1", AH_RUNNING)]
    folder, cfg, where, flag, why = ah_setup("report", lines)
    if why:
        return False, why
    # A foreground spawn carries its report in its own result: the owed text says to rewrite from it now.
    why = ah_owed_refusal(folder, cfg, where, AH_OWED_FOREGROUND) or ah_spawn_held(folder, cfg, where, flag)
    if why:
        return False, why
    ah_write_transcript(where, lines + [ah_result("t1", AH_REPLY, AH_RUNNING)])
    why = ah_opened(folder, cfg, where, flag)
    return (False, why) if why else (True, "a parsed reply clears the hold: the next call passes, the flag is gone, the rewrite flag is set")


@ah_timed
def _ah_stop_passes_while_held():
    """RED: Stop prints nothing while the agent runs, and blocks while the audit is owed (the control, run first)."""
    lines = [ah_spawn("t1", AH_RUNNING)]
    folder, cfg, where, flag, why = ah_setup("stop-held", lines)
    if why:
        return False, why
    blocked, reason = ah_stop_block(ah_stop(folder, cfg, where))
    if not blocked or "Audit:" not in reason:
        return False, "control: Stop did not block for the owed audit before the spawn: %r" % reason[:120]
    # Both owed texts tell the session to end its turn after a background spawn.
    why = ah_owed_words(reason, AH_OWED_BACKGROUND, "the owed Stop block") or ah_owed_refusal(folder, cfg, where, AH_OWED_BACKGROUND)
    if why:
        return False, why
    why = ah_spawn_held(folder, cfg, where, flag)
    if why:
        return False, why
    blocked, reason = ah_stop_block(ah_stop(folder, cfg, where))
    if blocked:
        return False, "Stop blocked while the audit agent runs: %s" % reason[:120]
    return True, "Stop blocks while the audit is owed and prints nothing while its agent runs"


@ah_timed
def _ah_stop_with_report_runs_rewrite_check():
    """RED: once the report is in, Stop runs the rewrite check: a token the audit lists MISSING, which the handoff lacks, blocks."""
    lines = [ah_spawn("t1", AH_RUNNING)]
    folder, cfg, where, flag, why = ah_setup("stop-report", lines)
    if why:
        return False, why
    with hu_config(cfg):
        write(ph.state_path(CA_SID), json.dumps({"ok": True, "tokens": []}))
    why = ah_spawn_held(folder, cfg, where, flag)
    if why:
        return False, why
    ah_write_transcript(where, lines + [ah_result("t1", AH_REPLY, AH_RUNNING)])
    blocked, reason = ah_stop_block(ah_stop(folder, cfg, where))
    if not blocked or "#40001" not in reason or "leaves out" not in reason:
        return False, "Stop after the report did not run the rewrite check on the MISSING token: %r" % reason[:160]
    return True, "after the report, Stop runs the rewrite check and blocks on the MISSING token"


# A background agent that ended before the audit: the audit lists its id as MISSING. Stop still requires that token: the
# audit's list is the word that counts, and only Stop's list of running agents drops an ended one (decision
# precompact-handoff, item 4).
AH_ENDED_AGENT = "b3d7e91f0c4a2e86"                 # a background agent's id; its completed notice is in the transcript
AH_ENDED_INPUT = {"description": "lane report", "prompt": "Write the report for the lane.", "run_in_background": True}
AH_ENDED_REPLY = ("MISSING\n- `#40001` open PR with no line in the handoff\n- `%s` agent report not in the handoff\n"
                  "DONE\n- `#40002` merged\n" % AH_ENDED_AGENT)


@ah_timed
def _ah_stop_requires_ended_agent_token():
    """RED: a MISSING token that names a background agent which has ended is still required at Stop, listed as MISSING and
    not as a running agent. The reply's `#40001` token blocks too (the control). A guard that drops an ended agent's
    token from the MISSING list fails this case."""
    # scan_jobs counts a background agent only with status async_launched, so the agent's launch carries it.
    launch = ah_line("user", [{"type": "tool_result", "tool_use_id": "w1", "content": "Async agent launched. agentId: " + AH_ENDED_AGENT}],
                     AH_RUNNING, toolUseResult={"isAsync": True, "status": "async_launched", "agentId": AH_ENDED_AGENT})
    lines = [ah_spawn("w1", AH_RUNNING, tool_input=AH_ENDED_INPUT), launch,
             ah_notice(AH_ENDED_AGENT, AH_RUNNING), ah_spawn("t1", AH_RUNNING)]
    folder, cfg, where, flag, why = ah_setup("stop-ended", lines)
    if why:
        return False, why
    with hu_config(cfg):
        write(ph.state_path(CA_SID), json.dumps({"ok": True, "tokens": []}))
    why = ah_spawn_held(folder, cfg, where, flag)
    if why:
        return False, why
    ah_write_transcript(where, lines + [ah_result("t1", AH_ENDED_REPLY, AH_RUNNING)])
    blocked, reason = ah_stop_block(ah_stop(folder, cfg, where))
    if not blocked or "#40001" not in reason:
        return False, "the control: Stop did not block on the reply's MISSING #40001 token: %r" % reason[:160]
    missing = "`%s` (%s)" % (AH_ENDED_AGENT, _hu_reread().REWRITE_WHY["missing"])
    if missing not in reason:
        return False, "Stop does not require the MISSING token of a background agent that has ended: %r" % reason[:160]
    return True, "Stop requires the MISSING token of a background agent that has ended, and lists it as MISSING"


@ah_timed
def _ah_gone_no_report_opens():
    """A control: a background agent's own `completed` notice with no reply opens the hold on the next call. The ended
    notices that are not completed pause it (the end-notice cases)."""
    lines = [ah_spawn("t1", AH_RUNNING), ah_launch("t1", AH_AGENT, AH_RUNNING)]
    folder, cfg, where, flag, why = ah_setup("gone", lines)
    if why:
        return False, why
    why = ah_spawn_held(folder, cfg, where, flag)
    if why:
        return False, why
    ah_write_transcript(where, lines + [ah_notice(AH_AGENT, 0)])
    why = ah_opened(folder, cfg, where, flag)
    return (False, why) if why else (True, "a completed notice with no reply opens the hold on the next call")


@ah_timed
def _ah_completed_then_respawn_opens():
    """A control: a background audit whose own `completed` notice arrives with no reply, then a later Audit: spawn that
    reports, opens the hold on the next call: the call passes, the flag is gone and the rewrite flag is set. It differs from
    the failed and stopped cases only in how the first audit ended, so it pins that a normal end pauses nothing. It passes
    on the code as it stands; a fix that carries any earlier end into a later spawn turns it red."""
    base = [ah_spawn("t1", AH_RUNNING), ah_launch("t1", AH_AGENT, AH_RUNNING)]
    folder, cfg, where, flag, why = ah_setup("completed-respawn", base)
    if why:
        return False, why
    why = ah_spawn_held(folder, cfg, where, flag)
    if why:
        return False, why
    ah_write_transcript(where, base + [ah_notice_status(AH_AGENT, 0, "completed")] + ah_respawn_lines())
    why = ah_opened(folder, cfg, where, flag)
    return (False, "after a completed audit and a later reported Audit: spawn: " + why) if why \
        else (True, "a completed audit followed by a later reported Audit: spawn opens the hold on the next call")


def ah_notice_status(agent, minutes, status):
    """The terminal notice of a background agent that ended with `status`, with no reply text."""
    note = "<task-notification>\n<task-id>%s</task-id>\n<status>%s</status>\n</task-notification>" % (agent, status)
    return ah_line("user", [{"type": "text", "text": note}], minutes)


def _ah_end_notice_pauses(status):
    """A background agent whose own notice ends `status` with no reply pauses the hold: the next call is refused, and the
    flag reads paused. Only a report or a `completed` notice clears the hold; the other ends do not."""
    lines = [ah_spawn("t1", AH_RUNNING), ah_launch("t1", AH_AGENT, AH_RUNNING)]
    folder, cfg, where, flag, why = ah_setup("end-" + status, lines)
    if why:
        return False, why
    why = ah_spawn_held(folder, cfg, where, flag)
    if why:
        return False, why
    ah_write_transcript(where, lines + [ah_notice_status(AH_AGENT, 0, status)])
    why = ah_paused(folder, cfg, where, flag)
    return (False, why) if why else (True, "a %s notice with no reply pauses the hold: the next call is refused" % status)


@ah_timed
def _ah_failed_notice_pauses():
    """RED: a background agent whose own notice ends `failed`, with no reply, pauses the hold on the next call. A later
    Audit: spawn that reports does not clear that pause either (_ah_failed_then_respawn_pauses). The first part passes on
    the code as it stands; the respawn part fails there, since the reported respawn alone clears the hold."""
    ok, msg = _ah_end_notice_pauses("failed")
    if not ok:
        return False, msg
    return _ah_failed_then_respawn_pauses()


@ah_timed
def _ah_killed_notice_pauses():
    """RED: a background agent whose own notice ends `killed`, with no reply, pauses the hold on the next call. Red on the
    old code, which reads any terminal notice as gone and clears the hold."""
    return _ah_end_notice_pauses("killed")


@ah_timed
def _ah_stopped_notice_pauses():
    """RED: a background agent whose own notice ends `stopped`, with no reply, pauses the hold on the next call. Red on the
    old code, which reads any terminal notice as gone and clears the hold."""
    return _ah_end_notice_pauses("stopped")


@ah_timed
def _ah_old_spawn_pauses():
    """RED: a spawn past the old 20-minute cap, with no reply and no end notice, and a transcript silent since that spawn,
    pauses the hold on the next call: that call is refused, not allowed. Red on the old code, which opens the hold there.
    The transcript's mtime is set to the spawn too, so the silence holds whichever of the two the hold reads."""
    lines = [ah_spawn("t1", AH_OLD)]
    folder, cfg, where, flag, why = ah_setup("old", lines)
    if why:
        return False, why
    ah_mtime(os.path.join(where, CA_TRANSCRIPT), AH_OLD)
    why = ah_spawn_held(folder, cfg, where, flag)
    if why:
        return False, why
    why = ah_paused(folder, cfg, where, flag)
    return (False, why) if why else (True, "a spawn past the old cap, silent since, pauses the hold: the next call is refused")


@ah_timed
def _ah_unreadable_transcript_pauses():
    """RED: a session transcript that cannot be read pauses the hold on the next call (fail closed): that call is refused,
    not allowed. Red on the old code, which opens the hold there."""
    folder, cfg, where, flag, why = ah_setup("unreadable", None)
    if why:
        return False, why
    why = ah_spawn_held(folder, cfg, where, flag)
    if why:
        return False, why
    why = ah_paused(folder, cfg, where, flag)
    return (False, why) if why else (True, "an unreadable transcript pauses the hold: the next call is refused")


@ah_timed
def _ah_denied_spawn_reowes():
    """RED: a spawn whose result is an error holds nothing: the next call is refused by compaction-audit and names the remedy."""
    lines = [ah_spawn("t1", AH_RUNNING)]
    folder, cfg, where, flag, why = ah_setup("denied", lines)
    if why:
        return False, why
    why = ah_spawn_held(folder, cfg, where, flag)
    if why:
        return False, why
    ah_write_transcript(where, lines + [ah_error("t1", "Agent failed to start", AH_RUNNING)])
    got = ah_call(folder, cfg, where, "Bash", CA_BASH)
    why = ov_want(got[0], got[1], "deny", AH_RULE)
    if why:
        return False, "the call after a denied Audit: spawn was not refused: %s" % why
    if "Audit:" not in got[1]:
        return False, "the refusal after a denied Audit: spawn does not name the Audit: remedy: %s" % got[1][:120]
    return True, "a denied Audit: spawn owes the audit again: the next call is refused and names the remedy"


@ah_timed
def _ah_old_compaction_report_ignored():
    """RED: a report from before the last compact_boundary does not clear the hold of the newer spawn."""
    lines = [ah_spawn("t1", 10), ah_result("t1", AH_REPLY, 9), ah_boundary(5), ah_spawn("t2", AH_RUNNING)]
    folder, cfg, where, flag, why = ah_setup("old-report", lines)
    if why:
        return False, why
    got = ah_call(folder, cfg, where, "Bash", CA_BASH)
    why = ov_want(got[0], got[1], "deny", AH_RULE)
    if why:
        return False, "control: the owed audit before the newer spawn was not refused: %s" % why
    why = ah_spawn_held(folder, cfg, where, flag)
    if why:
        return False, why
    why = ah_held_refusal(folder, cfg, where)
    if why:
        return False, "the older report cleared the hold of the newer spawn: " + why
    return True, "a report from before the last compact_boundary does not clear the hold of the newer spawn"


@ah_timed
def _ah_agent_call_never_held():
    """RED: a call made inside an agent is never refused while the hold runs (only the main session's calls are held)."""
    lines = [ah_spawn("t1", AH_RUNNING)]
    folder, cfg, where, flag, why = ah_setup("agent-call", lines)
    if why:
        return False, why
    why = ah_spawn_held(folder, cfg, where, flag)
    if why:
        return False, why
    got = ah_call(folder, cfg, where, "Bash", CA_BASH, agent_id=AH_AGENT)
    why = ov_want(got[0], got[1], "allow", AH_RULE)
    if why:
        return False, "an agent's Bash call was refused by the hold: %s" % why
    return True, "an agent's call is never held"


@ah_timed
def _ah_no_transcript_path_clears_at_spawn():
    """A pin, green on the current guard as on the hold: a payload with no transcript_path clears at the spawn, as today."""
    folder, cfg, where, flag, why = ah_setup("no-path", None)
    if why:
        return False, why
    got = ah_call(folder, cfg, where, "Agent", CA_AUDIT, transcript=None)
    why = ov_want(got[0], got[1], "allow", AH_RULE)
    if why:
        return False, "the Audit: spawn with no transcript_path was not let through: %s" % why
    if os.path.isfile(flag):
        return False, "a payload with no transcript_path kept the audit flag after the spawn"
    if not os.path.isfile(ah_paths(cfg)["rewrite"]):
        return False, "a payload with no transcript_path cleared the flag without setting the rewrite flag"
    return True, "a payload with no transcript_path clears at the spawn and sets the rewrite flag"


def ah_prompt(folder, cfg, where, text):
    """One prompt the owner types, through the copy's prompt hook (local_time.py). -> what the hook printed."""
    body = {"session_id": CA_SID, "hook_event_name": "UserPromptSubmit", "prompt": text, "cwd": where}
    return ah_hook(folder, "local_time.py", body, cfg, where, []).stdout or ""


def ah_log_on_case_clock(cfg):
    """Restamp the config folder's guard.log to AH_NOW. The guard stamps a row with the real time, the prompt hook reads
    LOCAL_TIME_NOW, and a one-call override binds only to a refusal logged just before it."""
    path = os.path.join(cfg, "guard.log")
    with open(path, encoding="utf-8") as f:
        rows = f.read().splitlines()
    write(path, "".join(AH_NOW + "\t" + row.split("\t", 1)[1] + "\n" for row in rows))


def ah_owner_lifts(folder, cfg, where):
    """The control on a closed stop: a plain message the owner types lifts nothing, his `override compaction-audit` lets
    exactly one refused call through, and the timed form lets two through. -> why."""
    def bash(want):
        got = ah_call(folder, cfg, where, "Bash", CA_BASH)
        return ov_want(got[0], got[1], want, AH_RULE)

    why = bash("deny")
    if why:
        return "before any prompt: " + why
    ah_prompt(folder, cfg, where, "ok, carry on. what are you waiting for?")
    why = bash("deny")
    if why:
        return "a plain message from the owner lifted the stop: " + why
    ah_log_on_case_clock(cfg)
    ah_prompt(folder, cfg, where, AH_OVERRIDE)
    why = bash("allow")
    if why:
        return "%r did not let one refused call through: %s" % (AH_OVERRIDE, why)
    why = bash("deny")
    if why:
        return "%r let a second call through: %s" % (AH_OVERRIDE, why)
    ah_prompt(folder, cfg, where, AH_OVERRIDE + " 10m")
    why = bash("allow") or bash("allow")
    if why:
        return "the timed form %r did not let two calls through: %s" % (AH_OVERRIDE + " 10m", why)
    return ""


def ah_lift_words(text, what, want=(), never=()):
    """"" when `text` says a plain message lifts nothing, names the override, holds each part of `want`, and holds neither
    "until the owner acts" nor a part of `never`. -> why."""
    low = text.lower()
    for part in ("until the owner acts",) + never:
        if part in low:
            return "%s still says %r: %s" % (what, part, text[:600])
    for part in ("plain message", "lifts nothing", AH_OVERRIDE) + want:
        if part not in low:
            return "%s does not say %r: %s" % (what, part, text[:600])
    return ""


@ah_timed
def _ah_held_refusal_names_no_release_hour():
    """RED: the held refusal, the paused refusal and the Stop notice say what lifts the stop: a plain message from the
    owner lifts nothing, and his override does. The held refusal names no clock hour, since no time releases the hold
    (decision precompact-handoff, item 21). The paused refusal does not say no call runs, since Read and Grep pass. A
    control first, on a held and on a paused stop: a typed plain message leaves it closed."""
    folder, cfg, where, flag, why = ah_setup("expiry", [ah_spawn("t1", AH_RUNNING)])
    if why:
        return False, why
    why = ah_spawn_held(folder, cfg, where, flag)
    if why:
        return False, why
    pfolder, pcfg, pwhere, _pflag, why = ah_setup("lift-paused", None)
    if why:
        return False, why
    ah_write_paused(pcfg)
    why = ah_owner_lifts(folder, cfg, where)
    if why:
        return False, "held: " + why
    why = ah_owner_lifts(pfolder, pcfg, pwhere)
    if why:
        return False, "paused: " + why
    # The timed override above is still live in both config folders: each text is read on a session with no override.
    texts, vetoed, lifted = {}, {}, {}
    for state, name in (("held", "lift-words-held"), ("paused", "lift-words-paused")):
        tfolder, tcfg, twhere, tflag, why = ah_setup(name, [ah_spawn("t1", AH_RUNNING)] if state == "held" else None)
        if why:
            return False, why
        if state == "held":
            why = ah_spawn_held(tfolder, tcfg, twhere, tflag)
            if why:
                return False, why
        else:
            ah_write_paused(tcfg)
        got = ah_call(tfolder, tcfg, twhere, "Bash", CA_BASH)
        why = ov_want(got[0], got[1], "deny", AH_RULE)
        if why:
            return False, "a Bash call while %s: %s" % (state, why)
        texts[state] = got[1]
        for command, got_texts in (("kill -9 1", vetoed), ("GIT_DIR=/tmp/x git commit -m y", lifted)):
            got = ah_call(tfolder, tcfg, twhere, "Bash", {"command": command})
            why = ov_want(got[0], got[1], "deny", AH_RULE)
            if why:
                return False, "%r while %s: %s" % (command, state, why)
            got_texts[state] = got[1]
    if re.search(r"\d{1,2}:\d{2}", texts["held"]):
        return False, "the held refusal names a clock hour the hold opens at, which no release by time keeps: %s" % texts["held"][:160]
    for state, never in (("held", ()), ("paused", ("no call runs",))):
        what = "the %s refusal" % state
        why = ah_lift_words(texts[state], what, ("tell the owner", "wait"), never)
        if why:
            return False, why
        if texts[state].count("`%s`" % AH_OVERRIDE) != 1:
            return False, "%s does not print the one-call override line exactly once: %s" % (what, texts[state][:600])
    for state, text in vetoed.items():
        if "No override lifts this refusal." not in text:
            return False, "the %s refusal of a kill of pid 1 does not say no override lifts it: %s" % (state, text[:900])
        if "the override below lets" in text.lower() or "`%s`" % AH_OVERRIDE in text:
            return False, ("the %s refusal promises an override on a call no override lifts: %s"
                           % (state, text[:900]))
    for state, text in lifted.items():
        if "No override lifts this refusal." in text:
            return False, "the %s refusal of a git location variable says no override lifts it: %s" % (state, text[:900])
        if text.count("`%s`" % AH_OVERRIDE) != 1:
            return False, ("the %s refusal of a git location variable does not print the one-call override line "
                           "exactly once: %s" % (state, text[:900]))
    why = ah_lift_words(ah_stop_message(ah_stop(tfolder, tcfg, twhere)), "the Stop notice while paused")
    if why:
        return False, why
    return True, "both refusals and the notice say a plain message lifts nothing and name the override"


@ah_timed
def _ah_async_launch_is_not_gone():
    """RED: a background agent's launch result is not a terminal notice: with no notice the spawn still runs, and it holds."""
    lines = [ah_spawn("t1", AH_RUNNING), ah_launch("t1", AH_AGENT, AH_RUNNING)]
    folder, cfg, where, flag, why = ah_setup("async", lines)
    if why:
        return False, why
    why = ah_spawn_held(folder, cfg, where, flag) or ah_held_refusal(folder, cfg, where)
    return (False, why) if why else (True, "a background agent's launch result without its notice holds the call")


def ah_count_opens(cfg, run):
    """How many times `run()` opens the session's transcript, counted in this process under the config folder."""
    import builtins
    real_open = builtins.open
    seen = []

    def counting(file, *args, **kwargs):
        if os.path.basename(str(file)) == CA_TRANSCRIPT:
            seen.append(str(file))
        return real_open(file, *args, **kwargs)

    builtins.open = counting
    try:
        with hu_config(cfg):
            run()
    finally:
        builtins.open = real_open
    return len(seen)


@ah_timed
def _ah_parse_count():
    """RED: the cost. No flag or an owed flag reads no transcript. A held Stop reads it once (the old code reads it zero times)."""
    lines = [ah_spawn("t1", AH_RUNNING)]
    folder, cfg, where, flag, why = ah_setup("count", lines)
    if why:
        return False, why
    mod = _hu_reread()
    paths = ah_paths(cfg)
    payload = {"session_id": CA_SID, "hook_event_name": "Stop", "stop_hook_active": False, "cwd": where,
               "transcript_path": os.path.join(where, CA_TRANSCRIPT)}
    if os.path.isfile(paths["audit"]):
        os.remove(paths["audit"])
    no_flag = ah_count_opens(cfg, lambda: mod.audit_pending(payload))
    if no_flag != 0:
        return False, "a call with no audit flag read the transcript %d time(s), want 0" % no_flag
    write(paths["audit"], "1")
    owed = ah_count_opens(cfg, lambda: mod.audit_pending(payload))
    if owed != 0:
        return False, "a call while the audit is owed read the transcript %d time(s), want 0" % owed
    write(paths["audit"], "sent")

    def held_stop():
        saved_argv, saved_stdin = sys.argv, sys.stdin
        sys.argv, sys.stdin = ["reread_check.py", "--stop"], io.StringIO(json.dumps(payload))
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                mod.main()
        finally:
            sys.argv, sys.stdin = saved_argv, saved_stdin

    held = ah_count_opens(cfg, held_stop)
    if held != 1:
        return False, "a Stop while the audit agent runs read the transcript %d time(s), want 1" % held
    return True, "a call with no flag or an owed flag reads no transcript; a held Stop reads it once"


@ah_timed
def _ah_rewrite_after_report_sets_no_read_flag():
    """RED (ruling of 16:34 CST Dec 6, 2026): the session's own rewrite after the report sets no read flag, so the next
    Bash call passes with no Read. Red on the old code, which sets the read flag, so that call is refused by handoff-unread."""
    folder, cfg, where, _handoff, why = ah_rewrite_flow("r5-set", [ah_spawn("t1", AH_RUNNING)])
    if why:
        return False, why
    if os.path.isfile(ah_paths(cfg)["reread"]):
        return False, "the session's own rewrite after the report set the read flag, so the next call waits for a read"
    got = ah_call(folder, cfg, where, "Bash", CA_BASH)
    why = ov_want(got[0], got[1], "allow", AH_RULE)
    if why:
        return False, "the call after the session's own rewrite was not allowed: %s" % why
    return True, "the session's own rewrite after the report sets no read flag, and the next call passes with no Read"


@ah_timed
def _ah_second_rewrite_same_window_sets_no_flag():
    """A first and a second rewrite in the same window set no read flag, and the next Bash call passes (ruling of
    16:34 CST Dec 6, 2026). Red on the old code, whose first rewrite sets the flag."""
    folder, cfg, where, handoff, why = ah_rewrite_flow("r5-second", [ah_spawn("t1", AH_RUNNING)])
    if why:
        return False, why
    if os.path.isfile(ah_paths(cfg)["reread"]):
        return False, "the first rewrite after the report set the read flag"
    wrote = ah_call(folder, cfg, where, "Write", {"file_path": handoff, "content": AH_HANDOFF + "- `#40004` line\n"})
    why = ov_want(wrote[0], wrote[1], "allow", AH_RULE)
    if why:
        return False, "a second rewrite in the same window was refused: %s" % why
    write(handoff, AH_HANDOFF + "- `#40004` line\n")
    if os.path.isfile(ah_paths(cfg)["reread"]):
        return False, "a second rewrite in the same window set the read flag"
    got = ah_call(folder, cfg, where, "Bash", CA_BASH)
    why = ov_want(got[0], got[1], "allow", AH_RULE)
    if why:
        return False, "the call after the second rewrite was not allowed: %s" % why
    return True, "a first and a second rewrite in the same window set no read flag, and the next call passes"


@ah_timed
def _ah_partial_read_keeps_read_flag():
    """A partial Read keeps the read flag that PostCompact sets, and the whole Read clears it. The session's own rewrite
    owes no read now (ruling of 16:34 CST Dec 6, 2026), so the claim is checked on the compaction, which still owes
    one. Green on the old code and the new: PostCompact's read is unchanged."""
    folder = ca_copy("partial", drop_layout=False)
    cfg = ca_config("partial-cfg", None)
    handoff = os.path.join(cfg, "handoffs", CA_SID + ".md")
    write(handoff, AH_HANDOFF)   # six lines, so a Read of line 1 alone leaves the rest unread
    post = ca_hook(folder, "--post-compact", {"session_id": CA_SID}, cfg)
    if post.returncode != 0:
        return False, "setup: --post-compact exited %d" % post.returncode
    if not os.path.isfile(ah_paths(cfg)["reread"]):
        return False, "--post-compact set no read flag"
    part = ah_read_whole(folder, cfg, handoff, offset=1, limit=1)
    if part.returncode != 0 or not os.path.isfile(ah_paths(cfg)["reread"]):
        return False, "a partial Read of the handoff cleared the read flag"
    whole = ah_read_whole(folder, cfg, handoff)
    if whole.returncode != 0 or os.path.isfile(ah_paths(cfg)["reread"]):
        return False, "the whole Read after the partial one did not clear the read flag"
    return True, "a partial Read keeps the read flag set by PostCompact; the whole Read clears it"


@ah_timed
def _ah_failopen_rewrite_sets_no_read_flag():
    """A rewrite the guard fails open on sets no read flag, and the next Bash call passes (ruling of 16:34 CST Dec 6,
    2026). Red on the old code, whose fail-open path sets the flag."""
    folder, why = ah_crash_copy()
    if why:
        return False, why
    folder, cfg, where, _handoff, why = ah_rewrite_flow("r5-failopen", [ah_spawn("t1", AH_RUNNING)], folder=folder)
    if why:
        return False, why
    if not ca_crash_line(cfg):
        return False, "setup: the injected crash did not run on the rewrite, so the fail-open path is not tested"
    if os.path.isfile(ah_paths(cfg)["reread"]):
        return False, "a rewrite that failed open set the read flag, so the next call waits for a read"
    got = ah_call(folder, cfg, where, "Bash", CA_BASH)
    why = ov_want(got[0], got[1], "allow", AH_RULE)
    if why:
        return False, "the call after the fail-open rewrite was not allowed: %s" % why
    return True, "a rewrite that fails open sets no read flag, and the next call passes"


@ah_timed
def _ah_held_refusal_says_alone():
    """RED: the held refusal says the audit-brief command runs alone, in its own call: not chained and not beside
    another call."""
    folder, cfg, where, flag, why = ah_setup("held-brief", [ah_spawn("t1", AH_RUNNING)])
    if why:
        return False, why
    why = ah_spawn_held(folder, cfg, where, flag)
    if why:
        return False, why
    got = ah_call(folder, cfg, where, "Bash", CA_BASH)
    why = ov_want(got[0], got[1], "deny", AH_RULE)
    if why:
        return False, "a Bash call while the audit agent runs: %s" % why
    if "in its own call: not chained" not in got[1]:
        return False, ("the held refusal does not say the audit-brief command runs alone, in its own call: not chained: %s"
                       % got[1][:120])
    if "in parallel" not in got[1] and "beside another call" not in got[1]:
        return False, "the held refusal does not say the audit-brief command runs beside no other call: %s" % got[1][:900]
    return True, "the held refusal says the audit-brief command runs alone: not chained, not beside another call"


def ah_unwritable_flag_holds(folder, cfg, where, flag):
    """A silent agent whose pause cannot write the flag. The flag is made read-only, so the pause's write is refused and the
    flag stays `sent`. The hold still fails closed: a late report does not release it. The folder stays writable, so
    removing the flag is still allowed; the mode is put back after. A pause that swallows the refused write lets the late
    report clear the hold. -> why."""
    mode = os.stat(flag).st_mode & 0o777
    os.chmod(flag, 0o444)
    try:
        try:
            with open(flag, "a", encoding="utf-8"):
                pass
        except OSError:
            pass
        else:
            return "setup: the read-only audit flag accepts a write (running as root?), so no pause write is refused"
        got = ah_call(folder, cfg, where, "Bash", CA_BASH)
        why = ov_want(got[0], got[1], "deny", AH_RULE)
        if why:
            return "a silent audit agent with an unwritable flag did not hold the session: %s" % why
        lines = [ah_spawn("t1", AH_SILENT), ah_launch("t1", AH_AGENT, AH_SILENT), ah_result("t1", AH_REPLY, 0)]
        ah_write_transcript(where, lines)
        ah_mtime(os.path.join(where, CA_TRANSCRIPT), 0)
        rewrite = ah_paths(cfg)["rewrite"]
        if os.path.isfile(rewrite):
            os.remove(rewrite)
        got = ah_call(folder, cfg, where, "Bash", CA_BASH)
        why = ov_want(got[0], got[1], "deny", AH_RULE)
        if why:
            return "a late report released the hold after the pause's write to the audit flag was refused: %s" % why
        if os.path.isfile(rewrite):
            return "a late report set the rewrite flag after the pause's write to the audit flag was refused"
        return ""
    finally:
        if os.path.isfile(flag):   # a late report that clears the hold removes the flag: nothing is left to restore
            os.chmod(flag, mode)


@contextlib.contextmanager
def ah_flag_cleared_before_rw_open(flag):
    """A parallel check clears the audit flag just before the hold opens it read-write. The first read-write open of the
    flag removes the flag, so the real open then fails, as reread_check's `r+b` open does on a flag that is gone. Yields
    the read-write opens of the flag that this block saw: empty when the hold never opened the flag that way."""
    import builtins
    real_open = builtins.open
    seen = []

    def racing(file, mode="r", *args, **kwargs):
        if "+" in mode and os.path.abspath(str(file)) == os.path.abspath(flag) and not seen:
            seen.append(mode)
            os.remove(flag)
        return real_open(file, mode, *args, **kwargs)

    builtins.open = racing
    try:
        yield seen
    finally:
        builtins.open = real_open


@ah_timed
def _ah_flag_cleared_before_open_reads_cleared():
    """RED: a parallel check clears the audit flag just before the hold's read-write open. The open fails, and the error path
    must read the flag as cleared: audit_held returns no state, no flag is written, and the next Bash call passes
    compaction-audit. Red on the old code, which writes `paused` on that failed open, so a successful audit pauses the
    session for good."""
    lines = [ah_spawn("t1", AH_RUNNING), ah_launch("t1", AH_AGENT, AH_RUNNING)]
    folder, cfg, where, flag, why = ah_setup("raced", lines)
    if why:
        return False, why
    why = ah_spawn_held(folder, cfg, where, flag)
    if why:
        return False, why
    mod = _hu_reread()
    payload = {"session_id": CA_SID, "cwd": where, "transcript_path": os.path.join(where, CA_TRANSCRIPT)}
    with hu_config(cfg), ah_flag_cleared_before_rw_open(flag) as seen:
        state = mod.audit_held(payload)[0]
    if not seen:
        return False, "setup: the hold never opened the audit flag read-write, so no parallel clear ran"
    if state != "":
        return False, "a flag a parallel check cleared just before the hold's open reads as %r, want cleared" % state
    if os.path.isfile(flag):
        return False, "the hold wrote the audit flag after a parallel check cleared it: it reads %r" % ah_flag_text(flag)
    got = ah_call(folder, cfg, where, "Bash", CA_BASH)
    why = ov_want(got[0], got[1], "allow", AH_RULE)
    if why:
        return False, "the call after the cleared hold was refused by compaction-audit: %s" % why
    return True, "a flag a parallel check clears just before the hold's open reads as cleared: no flag is written, and the next call passes"


@ah_timed
def _ah_held_flag_holds_without_parallel_clear():
    """A control: the same running audit with no parallel clear. audit_held reads held, and the flag still reads sent. Green
    on the old code, so the race case's red comes from the race and not from this in-process read."""
    lines = [ah_spawn("t1", AH_RUNNING), ah_launch("t1", AH_AGENT, AH_RUNNING)]
    folder, cfg, where, flag, why = ah_setup("raced-control", lines)
    if why:
        return False, why
    why = ah_spawn_held(folder, cfg, where, flag)
    if why:
        return False, why
    mod = _hu_reread()
    payload = {"session_id": CA_SID, "cwd": where, "transcript_path": os.path.join(where, CA_TRANSCRIPT)}
    with hu_config(cfg):
        state = mod.audit_held(payload)[0]
    if state != "held":
        return False, "a running audit with no parallel clear reads %r, want held" % state
    text = ah_flag_text(flag)
    if text != "sent":
        return False, "a held audit reads the flag %r, want sent" % text
    return True, "a running audit with no parallel clear reads held, and the flag still reads sent"


@ah_timed
def _ah_silent_agent_pauses():
    """RED: a background audit agent whose own transcript has no write for 11 minutes (past the 600 s silence limit, measured
    from its spawn, which is older still) pauses the hold: the flag reads paused, the next call and an Audit: respawn are
    refused, and Stop names the override. A late report does not end the pause. The same silent agent with a flag that
    cannot be written still holds after a late report (ah_unwritable_flag_holds). Red on the old code, which holds the
    session until its 20-minute cap. The unwritable leg fails where a refused pause write is swallowed: audit_pause drops
    the error, so a late report clears the hold."""
    folder, cfg, where, flag, why = ah_agent_setup("silent", AH_SILENT, AH_SILENT)
    if why:
        return False, why
    why = ah_spawn_held(folder, cfg, where, flag)
    if why:
        return False, why
    why = ah_paused(folder, cfg, where, flag)
    if why:
        return False, why
    lines = [ah_spawn("t1", AH_SILENT), ah_launch("t1", AH_AGENT, AH_SILENT), ah_result("t1", AH_REPLY, 0)]
    write(os.path.join(where, CA_TRANSCRIPT), "\n".join(lines) + "\n")
    ah_mtime(os.path.join(where, CA_TRANSCRIPT), 0)
    why = ah_paused(folder, cfg, where, flag)
    if why:
        return False, "after a late report the pause did not hold: " + why
    folder, cfg, where, flag, why = ah_agent_setup("silent-unwritable", AH_SILENT, AH_SILENT)
    if why:
        return False, why
    why = ah_spawn_held(folder, cfg, where, flag)
    if why:
        return False, why
    why = ah_unwritable_flag_holds(folder, cfg, where, flag)
    if why:
        return False, why
    return True, "a silent audit agent pauses the hold, a late report does not end the pause, and an unwritable flag still holds"


@ah_timed
def _ah_quiet_agent_stays_held():
    """A control: a background audit agent silent for 9 minutes (under the 600 s limit) still holds the session with the
    end-your-turn refusal, and the flag still reads sent. Green on the old code, whose hold runs to 20 minutes: the mutant
    run in the commit shows the control goes red when the hold opens at once."""
    folder, cfg, where, flag, why = ah_agent_setup("quiet", AH_QUIET, AH_QUIET)
    if why:
        return False, why
    why = ah_spawn_held(folder, cfg, where, flag)
    if why:
        return False, why
    why = ah_held_refusal(folder, cfg, where)
    if why:
        return False, "an agent silent for 9 minutes does not hold the session: " + why
    text = ah_flag_text(flag)
    if text != "sent":
        return False, "an agent silent for 9 minutes reads the flag %r, want sent" % text
    return True, "an audit agent silent for 9 minutes still holds the session: end your turn, the flag reads sent"


@ah_timed
def _ah_fresh_agent_write_keeps_old_spawn_held():
    """RED: the silence is measured from the later of the spawn and the agent's own transcript write. A spawn 30 minutes old
    (past the old 20-minute cap) whose agent wrote one minute ago still holds the session. Red on the old code, which
    releases the hold at its cap whatever the agent writes."""
    folder, cfg, where, flag, why = ah_agent_setup("fresh", 30, 1)
    if why:
        return False, why
    why = ah_spawn_held(folder, cfg, where, flag)
    if why:
        return False, why
    why = ah_held_refusal(folder, cfg, where)
    return (False, why) if why else (True, "a spawn past the old cap still holds while its agent wrote a minute ago")


AH_PREFIX = "a7f3c9e10b2d4e5"   # the audit agent's id less its last character: a TaskStop of it must not match the audit agent


@ah_timed
def _ah_task_stop_pauses():
    """RED: a TaskStop of the audit agent, written into the transcript, pauses the hold: the next call is refused, the flag
    reads paused, Stop names the override. A TaskStop of an id that only starts with the audit agent's id leaves the hold
    running, so the pause is the named agent's. A killed or completed notice of the agent after the stop, with no reply,
    leaves the pause too, and a later reported Audit: spawn leaves it too (_ah_stop_then_respawn_pauses). That last
    sub-check fails on the code as it stands: the respawn's report alone is read there, so the hold clears."""
    folder, cfg, where, flag, why = ah_agent_setup("stop", 1, 1)
    if why:
        return False, why
    why = ah_spawn_held(folder, cfg, where, flag)
    if why:
        return False, why
    base = [ah_spawn("t1", 1), ah_launch("t1", AH_AGENT, 1)]
    ah_write_transcript(where, base + ah_stop_lines(AH_PREFIX, "t2", 0))
    why = ah_held_refusal(folder, cfg, where)
    if why:
        return False, "a TaskStop of a prefix id did not leave the hold running: " + why
    if ah_flag_text(flag) != "sent":
        return False, "a TaskStop of a prefix id changed the audit flag to %r, want 'sent'" % ah_flag_text(flag)
    ah_write_transcript(where, base + ah_stop_lines(AH_PREFIX, "t2", 0) + ah_stop_lines(AH_AGENT, "t3", 0))
    why = ah_paused(folder, cfg, where, flag)
    if why:
        return False, "after a TaskStop of the audit agent: " + why
    for status in ("killed", "completed"):
        ok, msg = _ah_stop_then_notice_pauses(status)
        if not ok:
            return False, msg
    ok, msg = _ah_stop_then_respawn_pauses()
    if not ok:
        return False, msg
    return True, "a TaskStop of the audit agent pauses the hold, a later reported Audit: spawn does not clear the pause, a killed or completed notice after it does not, and a TaskStop of a prefix id does not"


def ah_respawn_lines(tu="t3"):
    """A foreground Audit: respawn that reports: its spawn, and the result that holds the parsed reply. The transcript
    holds it when the guard judges the next call, as it does after a respawn the session already made."""
    return [ah_spawn(tu, 0), ah_result(tu, AH_REPLY, 0)]


def _ah_stop_then_respawn_pauses():
    """A TaskStop of the audit agent pauses the hold, and a later Audit: spawn that reports does not clear the pause: the
    next call is refused, the flag reads paused and Stop names the override. On the code as it stands the scan resets at
    the respawn, reads the reported respawn alone, and clears the hold on the next call, so this fails there."""
    base = [ah_spawn("t1", AH_RUNNING), ah_launch("t1", AH_AGENT, AH_RUNNING)]
    folder, cfg, where, flag, why = ah_setup("stop-respawn", base)
    if why:
        return False, why
    why = ah_spawn_held(folder, cfg, where, flag)
    if why:
        return False, why
    ah_write_transcript(where, base + ah_stop_lines(AH_AGENT, "t2", 0) + ah_respawn_lines())
    why = ah_paused(folder, cfg, where, flag)
    return (False, "after a TaskStop of the audit agent and a later reported Audit: spawn: " + why) if why \
        else (True, "a later reported Audit: spawn does not clear a TaskStop's pause")


def _ah_failed_then_respawn_pauses():
    """A background audit whose own notice ends `failed`, then a later Audit: spawn that reports: the next call is refused,
    the flag reads paused and Stop names the override. On the code as it stands the scan resets at the respawn and clears
    the hold on the reported respawn, so this fails there."""
    base = [ah_spawn("t1", AH_RUNNING), ah_launch("t1", AH_AGENT, AH_RUNNING)]
    folder, cfg, where, flag, why = ah_setup("failed-respawn", base)
    if why:
        return False, why
    why = ah_spawn_held(folder, cfg, where, flag)
    if why:
        return False, why
    ah_write_transcript(where, base + [ah_notice_status(AH_AGENT, 0, "failed")] + ah_respawn_lines())
    why = ah_paused(folder, cfg, where, flag)
    return (False, "after a failed audit and a later reported Audit: spawn: " + why) if why \
        else (True, "a later reported Audit: spawn does not clear a failed audit's pause")


def _ah_stop_then_notice_pauses(status):
    """A TaskStop of the audit agent pauses the hold, and the agent's own notice after it, with no reply, does not clear the
    pause: the next call is refused and the flag reads paused. Red on the old code, whose notice read clears the hold."""
    base = [ah_spawn("t1", AH_RUNNING), ah_launch("t1", AH_AGENT, AH_RUNNING)]
    folder, cfg, where, flag, why = ah_setup("stop-" + status, base)
    if why:
        return False, why
    why = ah_spawn_held(folder, cfg, where, flag)
    if why:
        return False, why
    ah_write_transcript(where, base + ah_stop_lines(AH_AGENT, "t2", 0) + [ah_notice_status(AH_AGENT, 0, status)])
    why = ah_paused(folder, cfg, where, flag)
    return (False, "after a TaskStop of the audit agent and its %s notice: %s" % (status, why)) if why \
        else (True, "a %s notice after a TaskStop of the audit agent leaves the hold paused" % status)


@ah_timed
def _ah_restart_notice_pauses():
    """RED: a restart notice that names the audit agent (`are now stopped`, then `(task <id>)`), with no reply, pauses the
    hold: the next call is refused naming the owner's override, and the flag reads paused. A control first: before the
    notice, a running agent that is not silent holds the call, so the pause can only come from the notice. Red on the
    mutant that drops the reminder path of stall_watch.closed_by_notice: the agent then reads as running and holds."""
    folder, cfg, where, flag, why = ah_agent_setup("restart", AH_RUNNING, AH_RUNNING)
    if why:
        return False, why
    why = ah_spawn_held(folder, cfg, where, flag)
    if why:
        return False, why
    why = ah_held_refusal(folder, cfg, where)
    if why:
        return False, "control: a running audit agent does not hold the session before the restart notice: " + why
    lines = [ah_spawn("t1", AH_RUNNING), ah_launch("t1", AH_AGENT, AH_RUNNING)]
    ah_write_transcript(where, lines + [json.dumps(fg_restart_reminder([AH_AGENT]))])
    ah_mtime(os.path.join(where, CA_TRANSCRIPT), 0)
    why = ah_paused(folder, cfg, where, flag)
    return (False, why) if why else (True, "a restart notice that names the audit agent pauses the hold: the next call is refused")


@ah_timed
def _ah_post_compact_keeps_pause():
    """RED: PostCompact does not end a pause: with the flag reading paused, PostCompact leaves it paused. Red on the old code,
    which writes the owed flag `1` over it."""
    folder, cfg, where, _flag, why = ah_setup("keep-post", None)
    if why:
        return False, why
    flag = ah_write_paused(cfg)
    proc = ca_hook(folder, "--post-compact", {"session_id": CA_SID}, cfg)
    if proc.returncode != 0:
        return False, "setup: --post-compact exited %d" % proc.returncode
    text = ah_flag_text(flag)
    return (False, "PostCompact ended the pause: the audit flag reads %r, want %r" % (text, AH_PAUSED)) if text != AH_PAUSED \
        else (True, "PostCompact leaves a paused audit flag paused")


@ah_timed
def _ah_session_end_keeps_pause():
    """RED: SessionEnd with reason clear does not delete a paused audit flag: no path ends a pause. Red on the old
    code, which removes the audit flag with the other flags of the old session."""
    folder, cfg, where, _flag, why = ah_setup("keep-end", None)
    if why:
        return False, why
    flag = ah_write_paused(cfg)
    proc = ah_session_end(folder, cfg, where)
    if proc.returncode != 0:
        return False, "setup: --session-end exited %d" % proc.returncode
    if not os.path.isfile(flag):
        return False, "SessionEnd with reason clear deleted the paused audit flag"
    text = ah_flag_text(flag)
    return (False, "SessionEnd changed the paused audit flag to %r" % text) if text != AH_PAUSED \
        else (True, "SessionEnd with reason clear leaves a paused audit flag")


@ah_timed
def _ah_sweep_keeps_pause():
    """RED: the sweep that a SessionStart runs does not delete a paused audit flag older than STALE_AGE. The sweep reads the
    real clock (time.time), so this case ages the file against the real clock by 60 days, well past the 30-day limit; the
    assert reads no date, only the flag's text. Red on the old code, which sweeps every audit flag that old."""
    folder, cfg, where, _flag, why = ah_setup("keep-sweep", None)
    if why:
        return False, why
    flag = ah_write_paused(cfg)
    old = time.time() - 60 * 86400
    os.utime(flag, (old, old))
    proc = ah_reorient(folder, cfg, where)
    if proc.returncode != 0:
        return False, "setup: --reorient exited %d" % proc.returncode
    if not os.path.isfile(flag):
        return False, "the sweep deleted a paused audit flag that is older than the stale age"
    text = ah_flag_text(flag)
    return (False, "the sweep changed the paused audit flag to %r" % text) if text != AH_PAUSED \
        else (True, "the sweep leaves an old paused audit flag paused")


@ah_timed
def _ah_restart_keeps_pause():
    """A pin: a restart (SessionStart, source resume) leaves a paused audit flag paused. Green on the old code, which never
    touches the flag at a restart; the mutant run in the commit shows the case red when a restart deletes it."""
    folder, cfg, where, _flag, why = ah_setup("keep-restart", None)
    if why:
        return False, why
    flag = ah_write_paused(cfg)
    proc = ah_reorient(folder, cfg, where)
    if proc.returncode != 0:
        return False, "setup: --reorient exited %d" % proc.returncode
    text = ah_flag_text(flag)
    return (False, "a restart changed the paused audit flag to %r" % text) if text != AH_PAUSED \
        else (True, "a restart leaves a paused audit flag paused")


@ah_timed
def _ah_checkin_wake_pauses_silent_agent():
    """RED: the one-time check-in fires 11 minutes after the spawn, and the audit agent has written nothing since its spawn.
    The wake's Stop judges the silence: the flag reads paused, and the next call is refused naming the owner's override.
    Red on the old code, whose Stop leaves the flag at sent until its 20-minute cap."""
    folder, cfg, where, flag, why = ah_agent_setup("checkin-wake", AH_SILENT, AH_SILENT)
    if why:
        return False, why
    write(flag, "sent")   # the spawn marked the flag: the audit runs, and the wake comes with the agent still silent
    ah_stop(folder, cfg, where)
    text = ah_flag_text(flag)
    if text != AH_PAUSED:
        return False, "the check-in wake's Stop left the audit flag at %r with the agent silent 11 minutes, want %r" % (text, AH_PAUSED)
    why = ah_paused(folder, cfg, where, flag)
    return (False, why) if why else (True, "the check-in wake's Stop pauses a still-silent audit agent")


# The rewrite check's live jobs (decision precompact-handoff). A background agent still running at Stop is required in the
# rewrite unless it counts as later: the handoff was written after this compaction (AH_COMPACT), and the agent launched after
# that write. The ported pin is
# hooks/test_handoff_wave2.py's case_live_job_id_is_required, which runs only as a whole file.
AH_LATE = "a5b0d7c24e9f1386"                 # launched 2 minutes before AH_NOW: after the rewrite (5 minutes before)
AH_EARLY = "c3e8f1a06b7d2475"                # launched 9 minutes before AH_NOW: before the rewrite
AH_DONE = "DONE\n- `#40002` merged\n"        # an audit reply with no MISSING token, so only a live job can block the rewrite
AH_MISSING_LATE = "MISSING\n- `%s` agent report not in the handoff\n" % AH_LATE + AH_DONE   # the audit lists the late agent
AH_COMPACT = 12                              # the session's compaction, 12 minutes before AH_NOW: before the audit spawn


def _ah_rewrite_with_live_agent(name, agent, agent_minutes, reply=AH_DONE, handoff_minutes=5):
    """The audit reported `reply`, the session rewrote its handoff `handoff_minutes` before AH_NOW, and `agent` was launched
    `agent_minutes` before AH_NOW with no notice, so it still runs at Stop. The compaction comes before the audit spawn, so
    the audit reads after it. -> (the Stop process, "") or (None, why) when a step did not hold."""
    boundary = ah_boundary(AH_COMPACT)
    spawn = ah_spawn("t1", 10)
    folder, cfg, where, flag, why = ah_setup(name, [boundary, spawn])
    if why:
        return None, why
    why = ah_spawn_held(folder, cfg, where, flag)
    if why:
        return None, why
    # ah_launch omits status, and scan_jobs counts a background agent only with status async_launched: the launch
    # here carries it, so the agent is a live job at Stop.
    launch = ah_line("user", [{"type": "tool_result", "tool_use_id": "t2", "content": "Async agent launched. agentId: " + agent}],
                     agent_minutes, toolUseResult={"isAsync": True, "status": "async_launched", "agentId": agent})
    ah_write_transcript(where, [boundary, spawn, ah_result("t1", reply, 8), launch])
    write(ah_paths(cfg)["state"], json.dumps({"ok": True, "tokens": []}))
    handoff = ah_paths(cfg)["handoff"]
    write(handoff, AH_HANDOFF)
    ah_mtime(handoff, handoff_minutes)
    return ah_stop(folder, cfg, where), ""


@ah_timed
def _ah_stop_late_agent_not_required():
    """A background agent launched after the handoff was rewritten after this compaction, still running at Stop, is not one
    the rewrite must keep: Stop passes with no block at all. Main requires every running job, so main blocks it."""
    proc, why = _ah_rewrite_with_live_agent("live-late", AH_LATE, 2)
    if why:
        return False, why
    blocked, reason = ah_stop_block(proc)
    if blocked:
        return False, "Stop blocked a rewrite that leaves out only an agent launched after it was written: %r" % reason[:160]
    return True, "a rewrite that does not name an agent launched after it was written passes Stop with no block"


@ah_timed
def _ah_stop_pre_compaction_handoff_agent_required():
    """A background agent launched after a handoff that was written before this compaction is still required at Stop. No
    rewrite came after the compaction, so no agent counts as later: the audit lists the agent MISSING and it still runs, so
    Stop blocks and names its id."""
    # the handoff, 14 minutes before AH_NOW, is older than the compaction at AH_COMPACT (12 minutes before AH_NOW)
    proc, why = _ah_rewrite_with_live_agent("live-pre-compact", AH_LATE, 2, reply=AH_MISSING_LATE, handoff_minutes=14)
    if why:
        return False, why
    blocked, reason = ah_stop_block(proc)
    if not blocked or AH_LATE not in reason:
        return False, "Stop did not require the agent %s, launched after a handoff written before the compaction: %r" % (
            AH_LATE, reason[:160])
    return True, "a background agent launched after a handoff written before the compaction is required at Stop, and named"


@ah_timed
def _ah_stop_early_agent_still_required():
    """Control for the late case: a background agent launched before the handoff was rewritten, still running at Stop, stays
    required. A rewrite that does not name its id is refused at Stop, and the reason names the agent."""
    proc, why = _ah_rewrite_with_live_agent("live-early", AH_EARLY, 9)
    if why:
        return False, why
    blocked, reason = ah_stop_block(proc)
    if not blocked or AH_EARLY not in reason:
        return False, "Stop did not require the agent %s, launched before the handoff was written: %r" % (AH_EARLY, reason[:160])
    return True, "a rewrite that drops an agent launched before it was written is refused at Stop, naming the agent"


# Read-only spawns pass the hold (decision precompact-handoff, item 21; owner's card 1468, "1468 a", 17:20 CST Dec 30, 2026).
AX_EXPLORE = {"subagent_type": "Explore", "prompt": "Find the callers."}
AX_BUILDER = {"subagent_type": "builder", "prompt": "Fix it."}
AX_WF_EXPLORE = ("// agent('x', {agentType:'builder'})\nconst a = await parallel([() => agent('Find /* a', {agentType: 'Explore'}),\n"
                 " () => agent(`don't // ${args}\nstop`, {agentType: \"Explore\", label: 'b'})])\n"
                 "return agent({prompt: 'sum agent(', agentType: 'Explore'})")
AX_WF_HELD = (
    ("mixed", "agent('a', {agentType: 'Explore'}); agent('b', {agentType: 'builder'})"),
    ("no type", "agent('a', {agentType: 'Explore'}); agent('b')"),
    ("variable type", "agent('a', {agentType: args.kind})"),
    ("spread", "agent('a', {agentType: 'Explore', ...args})"),
    ("shared opts", "const o = {agentType: 'builder'}; agent('a', o || {agentType: 'Explore'})"),
    ("alias", "const go = agent; agent('a', {agentType: 'Explore'}); go('b')"),
    ("nested workflow", "agent('a', {agentType: 'Explore'}); workflow('ship')"),
    ("template call", "agent(`${agent('b', {agentType: 'builder'})}`, {agentType: 'Explore'})"),
    ("no agent call", "return args"),
)


def _ax_case(name, calls, want):
    def check():
        folder, cfg, where, flag, why = ah_setup(name, [ah_spawn("t1", AH_RUNNING), ah_launch("t1", AH_AGENT, AH_RUNNING)])
        why = why or ah_spawn_held(folder, cfg, where, flag)
        if why:
            return False, why
        write(os.path.join(where, "explore.js"), AX_WF_EXPLORE)
        write(os.path.join(where, "mixed.js"), AX_WF_HELD[0][1])
        bad = []
        for label, tool, tool_input in calls:
            got = ah_call(folder, cfg, where, tool, tool_input)
            why = ov_want(got[0], got[1], want, AH_RULE)
            if why:
                bad.append("%s: %s" % (label, why[:90]))
        return not bad, "; ".join(bad)
    return ah_timed(check)


AH_CHECKS = (
    ("compaction-audit hold: a running Audit: spawn holds the flag, and Bash is refused until its agent ends",
     _ah_held_refuses_bash),
    ("compaction-audit hold: the held refusal says the audit-brief command runs alone, in its own call: not chained",
     _ah_held_refusal_says_alone),
    ("compaction-audit hold: while the agent runs, a Read, the helper command, a disk cleanup and a second Audit: spawn pass",
     _ah_held_allows_read_helper_cleanup_respawn),
    ("compaction-audit hold: a parsed reply clears the hold, the flag goes and the rewrite flag is set",
     _ah_report_clears_and_sets_rewrite),
    ("compaction-audit hold: Stop blocks while the audit is owed and prints nothing while its agent runs",
     _ah_stop_passes_while_held),
    ("compaction-audit hold: after the report, Stop runs the rewrite check and blocks on a MISSING token",
     _ah_stop_with_report_runs_rewrite_check),
    ("compaction-audit hold: Stop requires the MISSING token of a background agent that has ended, as the audit lists it",
     _ah_stop_requires_ended_agent_token),
    ("compaction-audit hold: a background agent's completed notice with no reply opens the hold on the next call",
     _ah_gone_no_report_opens),
    ("compaction-audit hold: a completed audit followed by a later reported spawn opens the hold on the next call",
     _ah_completed_then_respawn_opens),
    ("compaction-audit hold: a spawn past the old cap, silent since, pauses the hold: the next call is refused",
     _ah_old_spawn_pauses),
    ("compaction-audit hold: an unreadable transcript pauses the hold: the next call is refused",
     _ah_unreadable_transcript_pauses),
    ("compaction-audit hold: a denied Audit: spawn owes the audit again, and the next call names the remedy",
     _ah_denied_spawn_reowes),
    ("compaction-audit hold: a report from before the last compact_boundary does not clear a newer hold",
     _ah_old_compaction_report_ignored),
    ("compaction-audit hold: a call made inside an agent is never held",
     _ah_agent_call_never_held),
    ("compaction-audit hold: pin, a payload with no transcript_path clears at the spawn as before",
     _ah_no_transcript_path_clears_at_spawn),
    ("compaction-audit hold: the refusals and the notice say a plain message lifts nothing, and name the override",
     _ah_held_refusal_names_no_release_hour),
    ("compaction-audit hold: a background agent's launch result without its notice still holds",
     _ah_async_launch_is_not_gone),
    ("compaction-audit hold: a held Stop reads the transcript once, and a call with no flag or an owed flag reads it never",
     _ah_parse_count),
    ("compaction-audit hold R5: the session's own rewrite after the report sets no read flag, and the next call passes",
     _ah_rewrite_after_report_sets_no_read_flag),
    ("compaction-audit hold R5: a first and a second rewrite in the same window set no read flag",
     _ah_second_rewrite_same_window_sets_no_flag),
    ("compaction-audit hold: a partial Read keeps the read flag PostCompact sets, and the whole Read clears it",
     _ah_partial_read_keeps_read_flag),
    ("compaction-audit hold R5: a rewrite that fails open sets no read flag",
     _ah_failopen_rewrite_sets_no_read_flag),
    ("compaction-audit hold: an audit agent silent for 11 minutes pauses the hold, a late report does not end it, and an unwritable flag still holds",
     _ah_silent_agent_pauses),
    ("compaction-audit hold: an audit agent silent for 9 minutes still holds the session, the flag reads sent",
     _ah_quiet_agent_stays_held),
    ("compaction-audit hold: a spawn past the old cap still holds while its agent wrote a minute ago",
     _ah_fresh_agent_write_keeps_old_spawn_held),
    ("compaction-audit hold: a TaskStop of the audit agent pauses the hold, a later reported spawn does not clear it, a killed or completed notice after it does not, and a prefix id does not",
     _ah_task_stop_pauses),
    ("compaction-audit hold: a restart notice that names the audit agent pauses the hold, and the pause holds",
     _ah_restart_notice_pauses),
    ("compaction-audit hold: a failed audit agent's notice with no reply pauses the hold, and a later reported spawn does not clear it",
     _ah_failed_notice_pauses),
    ("compaction-audit hold: a killed audit agent's notice with no reply pauses the hold, and the pause holds",
     _ah_killed_notice_pauses),
    ("compaction-audit hold: a stopped audit agent's notice with no reply pauses the hold, and the pause holds",
     _ah_stopped_notice_pauses),
    ("compaction-audit hold: PostCompact leaves a paused audit flag paused",
     _ah_post_compact_keeps_pause),
    ("compaction-audit hold: SessionEnd with reason clear leaves a paused audit flag paused",
     _ah_session_end_keeps_pause),
    ("compaction-audit hold: the sweep leaves an old paused audit flag paused",
     _ah_sweep_keeps_pause),
    ("compaction-audit hold: a restart leaves a paused audit flag paused",
     _ah_restart_keeps_pause),
    ("compaction-audit hold: the check-in wake's Stop pauses a still-silent audit agent",
     _ah_checkin_wake_pauses_silent_agent),
    ("compaction-audit hold: a parallel check that clears the flag just before the hold's read-write open leaves it cleared, and writes no flag",
     _ah_flag_cleared_before_open_reads_cleared),
    ("compaction-audit hold: a running audit agent with no parallel clear still reads held, and the flag reads sent",
     _ah_held_flag_holds_without_parallel_clear),
    ("compaction-audit hold: a background agent launched after the handoff was rewritten is not required at Stop",
     _ah_stop_late_agent_not_required),
    ("compaction-audit hold: a background agent launched before the handoff was rewritten is still required at Stop, and named",
     _ah_stop_early_agent_still_required),
    ("compaction-audit hold: a background agent launched after a handoff written before the compaction is required at Stop, and named",
     _ah_stop_pre_compaction_handoff_agent_required),
    ("compaction-audit hold: a held session may spawn an Explore agent", _ax_case("ax-explore",
        [("Agent", "Agent", AX_EXPLORE), ("Task", "Task", AX_EXPLORE)], "allow")),
    ("compaction-audit hold: a held session may run a Workflow of Explore agents only", _ax_case("ax-wf",
        [("script", "Workflow", {"script": AX_WF_EXPLORE}), ("scriptPath", "Workflow", {"scriptPath": "explore.js"})], "allow")),
    ("compaction-audit hold: a builder, general-purpose or untyped spawn stays held", _ax_case("ax-held",
        [("builder", "Agent", AX_BUILDER), ("general", "Agent", dict(AX_BUILDER, subagent_type="general-purpose")),
         ("untyped", "Agent", {"prompt": "x"})], "deny")),
    ("compaction-audit hold: a mixed or unreadable Workflow stays held", _ax_case("ax-wf-held",
        [(label, "Workflow", {"script": script}) for label, script in AX_WF_HELD]
        + [("saved name", "Workflow", {"name": "ship"}), ("missing file", "Workflow", {"scriptPath": "no.js"}),
           ("path wins", "Workflow", {"script": AX_WF_EXPLORE, "scriptPath": "mixed.js"})], "deny")),
)
# Joined like section 43700's log checks: LOG_CHECKS directly, each label's family set on LOG_FAMILY.
LOG_CHECKS = LOG_CHECKS + AH_CHECKS
for _label, _check in AH_CHECKS:
    LOG_FAMILY[_label] = FAMILY
