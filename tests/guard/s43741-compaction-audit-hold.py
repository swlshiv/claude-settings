# section 43741
FAMILY = "compaction-audit"
# The audit hold (decision precompact-handoff, item 16). An Audit: spawn no longer clears the audit flag at once: it marks
# the flag `sent`, and the flag stays on disk while the audit agent runs. The next call reads the spawn's own transcript
# record (the newest Audit: spawn after the last compact_boundary). A compaction sends two kinds of audit: the handoff
# audit and the owner-words audit (`Audit: owner words`). Each kind holds and pauses the same way, and the hold clears
# only when both kinds have ended. A reply, or a terminal notice for the spawn's own background agent, ends one kind's
# spawn and sets the rewrite flag once both have ended. A spawn that still runs holds every call but the helper
# command, the disk cleanup and another Audit: spawn, and the refusal tells the session to end its turn. A spawn that was
# denied owes the audit again. An agent's payload (agent_id) on every compaction hook path prints no block or rewrite
# order and sets no flag of the parent. There is no release by time (decision precompact-handoff, item 21): an agent silent for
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
AH_HELD = "end your turn"                   # the held refusal's words (guard_handoff.COMPACTION_AUDIT_HELD_REASON)
AH_REPLY = "MISSING\n- `#40001` open PR with no line in the handoff\nDONE\n- `#40002` merged\n"
AH_HANDOFF = "\n".join(["# Handoff", "", "## Goal", "Fix the handoff after the audit.", "", "## Open",
                        "- `#40002` line", "- `#40003` line", ""])
# The second audit (decision precompact-handoff, item 16): a compaction sends one of each kind, and the hold needs both.
AH_WORDS_INPUT = {"description": "audit words", "subagent_type": "Explore", "model": "sonnet",
                  "prompt": "Audit: owner words and handoff history: list what the handoff lost of his words.\nTranscript: "
                            + CA_TRANSCRIPT}
AH_WORDS_REPLY = "DONE\n- `#40002` merged\n"   # the owner-words reply: lists nothing the handoff lacks
AH_AGENT_WORDS = "b8e4d0f21c3e5f69"            # the owner-words background agent's id
AH_BUILD_INPUT = {"description": "build", "subagent_type": "Explore", "model": "sonnet",
                  "prompt": "Run the build and report the result.", "run_in_background": True}   # no Audit: marker
AH_AGENT_BUILD = "c9d5e1a32d4f6a70"            # a background build agent that is no audit: a live job
AH_SUB = "d4a1f0b2c3e5470a"                    # an agent's id, as its payload carries it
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
    return ah_line("user", [block], minutes,
                   toolUseResult={"isAsync": True, "status": "async_launched", "agentId": agent})   # as the harness writes it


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
        return "the refusal of a Bash call while the audit agent runs does not say to %s: %s" % (AH_HELD, got[1][:120])
    return ""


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


def ah_reorient(folder, cfg, where, source="resume"):
    """SessionStart from a restart (source `resume`), through swlshiv_precompaction --reorient. -> the process."""
    return ah_hook(folder, cfg, where, "swlshiv_precompaction.py", ["--reorient"],
                   {"hook_event_name": "SessionStart", "source": source})


def ah_session_end(folder, cfg, where):
    """SessionEnd with reason `clear`, through swlshiv_precompaction --session-end. -> the process."""
    return ah_hook(folder, cfg, where, "swlshiv_precompaction.py", ["--session-end"],
                   {"hook_event_name": "SessionEnd", "reason": "clear"})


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
    """Both audits reported, the next call cleared the hold, and the session wrote its handoff. The compaction sends the
    owner-words audit too (decision precompact-handoff, item 16), so this flow sends it after `lines` and reports it with
    the handoff audit. -> (folder, cfg, where, handoff, why); the read flag is checked by the caller. `folder` is a guard
    copy (default: the intact copy)."""
    lines = lines + [ah_spawn("t2", AH_RUNNING, tool_input=AH_WORDS_INPUT)]
    folder, cfg, where, flag, why = ah_setup(name, lines, folder)
    if why:
        return None, None, None, None, why
    why = ah_spawn_held(folder, cfg, where, flag)
    if why:
        return None, None, None, None, why
    ah_write_transcript(where, lines + [ah_result("t1", AH_REPLY, AH_RUNNING), ah_result("t2", AH_WORDS_REPLY, AH_RUNNING)])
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


@ah_timed
def _ah_held_refuses_bash():
    """RED: after an Audit: spawn whose agent runs, the flag holds and Bash is refused: end your turn."""
    folder, cfg, where, flag, why = ah_setup("held-bash", [ah_spawn("t1", AH_RUNNING)])
    if why:
        return False, why
    why = ah_spawn_held(folder, cfg, where, flag) or ah_held_refusal(folder, cfg, where)
    return (False, why) if why else (True, "a running Audit: spawn holds the flag, and Bash is refused until its agent ends")


@ah_timed
def _ah_held_allows_read_helper_cleanup_respawn():
    """RED: while the audit agent runs, a Read, the printed helper command, a disk cleanup and a second Audit: spawn
    all pass. The first step, the hold itself, is what the current guard fails."""
    lines = [ah_spawn("t1", AH_RUNNING)]
    folder, cfg, where, flag, why = ah_setup("held-allows", lines)
    if why:
        return False, why
    ah_write_transcript(os.path.join(folder, "hooks"), lines)   # the cleanup probe reads the transcript from hooks/
    why = ah_spawn_held(folder, cfg, where, flag)
    if why:
        return False, why
    handoff = ah_paths(cfg)["handoff"]
    read = ah_call(folder, cfg, where, "Read", {"file_path": handoff})
    why = ov_want(read[0], read[1], "allow", AH_RULE)
    if why:
        return False, "a Read of the handoff while the audit agent runs was not allowed: %s" % why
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
    return True, "while the audit agent runs, a Read, the helper command, a disk cleanup and a second Audit: spawn pass"


@ah_timed
def _ah_report_clears_and_sets_rewrite():
    """RED: a reply in the transcript clears the hold on the next call: the call passes, the audit flag is gone and the
    rewrite flag is set."""
    lines = [ah_spawn("t1", AH_RUNNING), ah_spawn("t2", AH_RUNNING, tool_input=AH_WORDS_INPUT)]
    folder, cfg, where, flag, why = ah_setup("report", lines)
    if why:
        return False, why
    why = ah_spawn_held(folder, cfg, where, flag)
    if why:
        return False, why
    ah_write_transcript(where, lines + [ah_result("t1", AH_REPLY, AH_RUNNING), ah_result("t2", AH_WORDS_REPLY, AH_RUNNING)])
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
    lines = [ah_spawn("t1", AH_RUNNING), ah_spawn("t2", AH_RUNNING, tool_input=AH_WORDS_INPUT)]
    folder, cfg, where, flag, why = ah_setup("stop-report", lines)
    if why:
        return False, why
    with hu_config(cfg):
        write(ph.state_path(CA_SID), json.dumps({"ok": True, "tokens": []}))
    why = ah_spawn_held(folder, cfg, where, flag)
    if why:
        return False, why
    ah_write_transcript(where, lines + [ah_result("t1", AH_REPLY, AH_RUNNING), ah_result("t2", AH_WORDS_REPLY, AH_RUNNING)])
    blocked, reason = ah_stop_block(ah_stop(folder, cfg, where))
    if not blocked or "#40001" not in reason or "leaves out" not in reason:
        return False, "Stop after the report did not run the rewrite check on the MISSING token: %r" % reason[:160]
    return True, "after the report, Stop runs the rewrite check and blocks on the MISSING token"


@ah_timed
def _ah_stop_past_cap_audit_agents_not_demanded():
    """RED: past the old 20-minute cap both audit agents are silent since their spawns, with no reply and no notice. The
    hold pauses (item 21), and the paused Stop names neither audit agent by id: a pause is never a live-job demand, so
    the rewrite check does not hold a silent agent open. Red on the old code, which holds the session at its cap, so the
    pause check fails first."""
    lines = [ah_spawn("t1", AH_OLD), ah_launch("t1", AH_AGENT, AH_OLD),
             ah_spawn("t2", AH_OLD, tool_input=AH_WORDS_INPUT), ah_launch("t2", AH_AGENT_WORDS, AH_OLD)]
    folder, cfg, where, flag, why = ah_setup("stop-past-cap", lines)
    if why:
        return False, why
    ah_mtime(os.path.join(where, CA_TRANSCRIPT), AH_OLD)   # silent since the spawns: past the silence limit
    why = ah_spawn_held(folder, cfg, where, flag)
    if why:
        return False, why
    why = ah_paused(folder, cfg, where, flag)
    if why:
        return False, "past the old cap, with both audit agents silent: " + why
    proc = ah_stop(folder, cfg, where)
    text = (proc.stdout or "") + (proc.stderr or "")
    named = [agent for agent in (AH_AGENT, AH_AGENT_WORDS) if agent in text]
    if named:
        return False, "the paused Stop names the audit agent %s: %r" % (named[0], text[:160])
    return True, "past the old cap, both silent audit agents pause the hold, and the paused Stop names neither audit agent"


def _ah_gone_no_report_opens():
    """A control: both audit agents' own `completed` notices, with no reply, open the hold on the next call. The ended
    notices that are not completed pause it (the end-notice cases). Each kind's agent must end for the hold to clear."""
    lines = [ah_spawn("t1", AH_RUNNING), ah_launch("t1", AH_AGENT, AH_RUNNING),
             ah_spawn("t2", AH_RUNNING, tool_input=AH_WORDS_INPUT), ah_launch("t2", AH_AGENT_WORDS, AH_RUNNING)]
    folder, cfg, where, flag, why = ah_setup("gone", lines)
    if why:
        return False, why
    why = ah_spawn_held(folder, cfg, where, flag)
    if why:
        return False, why
    ah_write_transcript(where, lines + [ah_notice(AH_AGENT, 0), ah_notice(AH_AGENT_WORDS, 0)])
    why = ah_opened(folder, cfg, where, flag)
    return (False, why) if why else (True, "a completed notice with no reply opens the hold on the next call")


@ah_timed
def _ah_completed_then_respawn_opens():
    """A control: both audit agents end with a `completed` notice and no reply, then a later handoff Audit: spawn that
    reports, opens the hold on the next call: the call passes, the flag is gone and the rewrite flag is set. It differs
    from the failed and stopped cases only in how the first audits ended, so it pins that a normal end pauses nothing. It
    passes on the code as it stands; a fix that carries any earlier end into a later spawn turns it red."""
    base = [ah_spawn("t1", AH_RUNNING), ah_launch("t1", AH_AGENT, AH_RUNNING),
            ah_spawn("t2", AH_RUNNING, tool_input=AH_WORDS_INPUT), ah_launch("t2", AH_AGENT_WORDS, AH_RUNNING)]
    folder, cfg, where, flag, why = ah_setup("completed-respawn", base)
    if why:
        return False, why
    why = ah_spawn_held(folder, cfg, where, flag)
    if why:
        return False, why
    ah_write_transcript(where, base + [ah_notice_status(AH_AGENT, 0, "completed"),
                                      ah_notice_status(AH_AGENT_WORDS, 0, "completed")] + ah_respawn_lines())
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


@ah_timed
def _ah_held_refusal_names_no_release_hour():
    """RED: the held refusal names no clock hour for the hold to open. The hold has no release by time (decision
    precompact-handoff, item 21): it ends at the report or the end notice, so a clock hour would promise a release that does
    not come. Red on the old code, which names the hour its 20-minute cap opens the hold."""
    lines = [ah_spawn("t1", AH_RUNNING)]
    folder, cfg, where, flag, why = ah_setup("expiry", lines)
    if why:
        return False, why
    why = ah_spawn_held(folder, cfg, where, flag)
    if why:
        return False, why
    got = ah_call(folder, cfg, where, "Bash", CA_BASH)
    why = ov_want(got[0], got[1], "deny", AH_RULE)
    if why:
        return False, "a Bash call while the audit agent runs: " + why
    if re.search(r"\d{1,2}:\d{2}", got[1]):
        return False, "the held refusal names a clock hour the hold opens at, which no release by time keeps: %s" % got[1][:160]
    return True, "the held refusal names no clock hour: the hold ends at the report or the end notice"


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
    """RED: the held refusal says the audit-brief command runs alone, in its own call: not chained."""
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
    return True, "the held refusal says the audit-brief command runs alone, in its own call: not chained"


# Every compaction hook path, with the script, argv and payload extras that settings.json's hook command runs it with.
AH_SUB_PATHS = (
    ("PreCompact", "swlshiv_precompaction.py", [], {}),
    ("PostCompact", "reread_check.py", ["--post-compact"], {}),
    ("SessionStart compact reorient", "swlshiv_precompaction.py", ["--reorient"], {"source": "compact"}),
    ("Stop checkpoint", "swlshiv_precompaction.py", ["--nudge"], {"hook_event_name": "Stop"}),
    ("Stop re-read check", "reread_check.py", ["--stop"], {"hook_event_name": "Stop"}),
)


def ah_install_prompt(cfg):
    """The installed prompt file in the config folder. The Stop checkpoint reads the sections a handoff must hold from it
    (swlshiv_precompaction.required_sections); with no prompt there, it reads none and stays silent."""
    target = os.path.join(cfg, "hooks", "precompact_handoff_prompt.md")
    os.makedirs(os.path.dirname(target), exist_ok=True)
    shutil.copy(os.path.join(REPO, "hooks", "precompact_handoff_prompt.md"), target)


def ah_nudge_path(cfg):
    """The parent session's Stop checkpoint state file (swlshiv_precompaction.run_nudge writes it)."""
    return os.path.join(cfg, "state", "handoff", CA_SID + ".nudge.json")


def ah_hook(folder, cfg, where, script, argv, extra, agent=None):
    """One run of a compaction hook of the copy. The payload is the parent session's, or an agent's when `agent` names it."""
    body = {"session_id": CA_SID, "cwd": where, "transcript_path": CA_TRANSCRIPT}
    body.update(extra)
    if agent:
        body["agent_id"] = agent
    return subprocess.run([sys.executable, os.path.join(folder, "hooks", script)] + argv, input=json.dumps(body),
                          capture_output=True, text=True, env=ca_env(cfg), timeout=120, cwd=where)


def ah_flag_files(cfg):
    """The parent session's flag files, by name, as their texts (None when a file is missing): the audit, re-read,
    rewrite and state files, and the checkpoint's nudge file."""
    paths = dict(ah_paths(cfg), nudge=ah_nudge_path(cfg))
    out = {}
    for key, path in sorted(paths.items()):
        try:
            with open(path, encoding="utf-8") as handle:
                out[key] = handle.read()
        except OSError:
            out[key] = None
    return out


def ah_compaction_flags(folder, cfg, where):
    """The state a compaction leaves before one hook leg: the parent's PostCompact sets the re-read, audit and plans
    flags, and the nudge state goes, since the checkpoint flags a handoff's mtime once. -> PostCompact's process."""
    try:
        os.remove(ah_nudge_path(cfg))
    except OSError:
        pass
    return ah_hook(folder, cfg, where, "reread_check.py", ["--post-compact"], {})


def _ah_agent_compaction_hooks_silent():
    """An agent's payload through every compaction hook path (PreCompact, PostCompact, the SessionStart compact
    reorient, the Stop checkpoint, the Stop re-read check) prints no block or rewrite order and sets no flag for the
    parent. The controls run the parent's own reorient, Stop checkpoint and re-read check first, and each must print,
    so a silent agent proves that the path ran."""
    folder = ca_copy("intact", drop_layout=False)
    cfg = ca_config("agent-cfg", None)
    ah_install_prompt(cfg)
    where = ca_where("agent")
    flag, why = ca_owed(folder, cfg)   # the parent's PostCompact and handoff Read: its audit and re-read flags are set
    if why:
        return False, why
    control = ah_hook(folder, cfg, where, "swlshiv_precompaction.py", ["--reorient"], {"source": "compact"})
    if "rewrite" not in (control.stdout or "").lower():
        return False, "control: the parent's own reorient prints no rewrite order: %r" % (control.stdout or "")[:120]
    setup = ah_compaction_flags(folder, cfg, where)
    if setup.returncode != 0:
        return False, "setup: the parent's PostCompact exited %d" % setup.returncode
    checkpoint = ah_hook(folder, cfg, where, "swlshiv_precompaction.py", ["--nudge"], {"hook_event_name": "Stop"})
    if '"decision"' not in (checkpoint.stdout or ""):
        return False, "control: the parent's own Stop checkpoint prints no block: %r" % (checkpoint.stdout or "")[:120]
    ah_compaction_flags(folder, cfg, where)
    stop = ah_hook(folder, cfg, where, "reread_check.py", ["--stop"], {"hook_event_name": "Stop"})
    if '"decision"' not in (stop.stdout or ""):
        return False, "control: the parent's own Stop re-read check prints no block: %r" % (stop.stdout or "")[:120]
    for label, script, argv, extra in AH_SUB_PATHS:
        ah_compaction_flags(folder, cfg, where)   # each leg starts from the state a compaction leaves
        before = ah_flag_files(cfg)
        proc = ah_hook(folder, cfg, where, script, argv, extra, agent=AH_SUB)
        out = proc.stdout or ""
        if '"decision"' in out or "rewrite" in out.lower():
            return False, "the %s path of an agent prints a block or a rewrite order for the parent: %r" % (label, out[:160])
        if ah_flag_files(cfg) != before:
            return False, "the %s path of an agent changed a flag file of the parent session" % label
    return True, ("an agent's payload through PreCompact, PostCompact, the SessionStart compact reorient, the Stop checkpoint "
                  "and the Stop re-read check prints no block or rewrite order and sets no parent flag")


def _ah_words_marker_copy_holds_shared_text():
    """The owner-words brief's marker is written twice: shared_names (the one home) and the fallback copy that
    swlshiv_precompaction keeps for an install whose sibling file lacks it. The copy must hold the shared text, or the
    fallback writes a brief the hold does not recognise. The source is read with ast, so a comment or a string cannot
    stand in for the assignment."""
    with open(os.path.join(os.path.dirname(GUARD), "swlshiv_precompaction.py"), encoding="utf-8") as handle:
        tree = ast.parse(handle.read())
    copies = [node.value.value for node in ast.walk(tree)
              if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str)
              and any(isinstance(target, ast.Name) and target.id == "AUDIT_WORDS_MARKER" for target in node.targets)]
    if len(copies) != 1:
        return False, "swlshiv_precompaction.py assigns AUDIT_WORDS_MARKER a text %d times, want the one fallback copy" % len(copies)
    shared = _shared_names_under_test().AUDIT_WORDS_MARKER
    if copies[0] != shared:
        return False, "the fallback copy of the owner-words marker reads %r, shared_names reads %r" % (copies[0], shared)
    return True, "the fallback copy of the owner-words marker in swlshiv_precompaction holds the shared text %r" % shared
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


AH_CHECKS = (
    ("compaction-audit hold: a running Audit: spawn holds the flag, and Bash is refused until its agent ends",
     _ah_held_refuses_bash),
    ("compaction-audit hold: the held refusal says the audit-brief command runs alone, in its own call: not chained",
     _ah_held_refusal_says_alone),
    ("compaction-audit hold: while the agent runs, a Read, the helper command, a disk cleanup and a second Audit: spawn pass",
     _ah_held_allows_read_helper_cleanup_respawn),
    ("compaction-audit hold: a parsed reply clears the hold, the flag goes and the rewrite flag is set",
     _ah_report_clears_and_sets_rewrite),
    ("compaction-audit hold: past the old cap, both silent audit agents pause the hold, and Stop names neither as a live job",
     _ah_stop_past_cap_audit_agents_not_demanded),
    ("compaction-audit hold: Stop blocks while the audit is owed and prints nothing while its agent runs",
     _ah_stop_passes_while_held),
    ("compaction-audit hold: after the report, Stop runs the rewrite check and blocks on a MISSING token",
     _ah_stop_with_report_runs_rewrite_check),
    ("compaction-audit hold: both audit agents' completed notices with no reply open the hold on the next call",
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
    ("compaction-audit hold: the held refusal names no clock hour the hold opens at",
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
    ("compaction-audit hold: the fallback copy of the owner-words marker in swlshiv_precompaction holds the shared text",
     _ah_words_marker_copy_holds_shared_text),
    ("compaction-audit hold: an agent's payload through every compaction hook path prints no block or rewrite order and sets no parent flag",
     _ah_agent_compaction_hooks_silent),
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
)
# Joined like section 43700's log checks: LOG_CHECKS directly, each label's family set on LOG_FAMILY.
LOG_CHECKS = LOG_CHECKS + AH_CHECKS
for _label, _check in AH_CHECKS:
    LOG_FAMILY[_label] = FAMILY
