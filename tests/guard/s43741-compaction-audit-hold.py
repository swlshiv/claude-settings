# section 43741
FAMILY = "compaction-audit"
# The audit hold (decision precompact-handoff, item 16). An Audit: spawn no longer clears the audit flag at once: it marks
# the flag `sent`, and the flag stays on disk while the audit agent runs. The next call reads the spawn's own transcript
# record (the newest Audit: spawn after the last compact_boundary). A reply, or a terminal notice for the spawn's own
# background agent, or an old record, clears the flag and sets the rewrite flag. An unreadable record keeps the flag, sets
# the rewrite flag and says so on stderr: the call passes, and the cap ends the hold once the record reads. A spawn that still runs
# holds every call but the helper command, the disk cleanup and another Audit: spawn, and the refusal tells the session
# to end its turn. A spawn that was denied owes the audit again.
# An agent's payload (agent_id) on every compaction hook path prints no block or rewrite order and sets no flag of the parent:
# the agent table case, which runs PreCompact, PostCompact, the SessionStart compact reorient, the Stop checkpoint and the
# Stop re-read check.
# The cases run the real guard as a subprocess (ca_call), and reread_check's --stop and its file hooks (ca_hook, ca_stop).
# Every case runs on a synthetic clock: LOCAL_TIME_NOW, which local_time.clock() reads. Each case's first step asserts that
# the flag holds right after the spawn (ah_spawn_held): a guard that clears the flag in the spawn's own call fails it.
# Helpers: ca_copy, ca_config, ca_owed, ca_call, ca_hook, ca_crash_line, CA_* (section 43700); _decision, ov_want (35642,
# 36421); hu_config (37949); _hu_reread (37949); cd_call, CD_FULL, CD_SWEEP (43721).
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
    """RED: past the hold cap both audit agents still run, with no reply and no notice. The rewrite is judged, and Stop
    names neither audit agent as a live job the rewrite must keep: reread_check's live jobs leave out the agents of the
    audits (`j not in agents`). A guard that keeps them in the list demands both by id. The control is a third background
    agent that is no audit: Stop names it, so the live-jobs path runs and the absence of the audits means something."""
    lines = [ah_spawn("t1", AH_OLD), ah_launch("t1", AH_AGENT, AH_OLD),
             ah_spawn("t2", AH_OLD, tool_input=AH_WORDS_INPUT), ah_launch("t2", AH_AGENT_WORDS, AH_OLD),
             ah_spawn("t3", AH_OLD, tool_input=AH_BUILD_INPUT), ah_launch("t3", AH_AGENT_BUILD, AH_OLD)]
    folder, cfg, where, flag, why = ah_setup("stop-past-cap", lines)
    if why:
        return False, why
    with hu_config(cfg):
        write(ph.state_path(CA_SID), json.dumps({"ok": True, "tokens": []}))
    why = ah_spawn_held(folder, cfg, where, flag)
    if why:
        return False, why
    why = ah_opened(folder, cfg, where, flag)
    if why:
        return False, why
    handoff = ah_paths(cfg)["handoff"]
    write(handoff, AH_HANDOFF)   # the session's rewrite, judged by the Stop that follows
    os.utime(handoff, (AH_BASE.replace(tzinfo=timezone.utc).timestamp(),) * 2)   # written on the synthetic clock, after the spawns
    blocked, reason = ah_stop_block(ah_stop(folder, cfg, where))
    if AH_AGENT_BUILD not in reason:
        return False, "control: Stop past the hold cap does not name the background build agent as a live job: %r" % reason[:160]
    named = [agent for agent in (AH_AGENT, AH_AGENT_WORDS) if agent in reason]
    if named:
        return False, "Stop past the hold cap demands the audit agent %s as a live job: %r" % (named[0], reason[:160])
    return True, "past the hold cap, Stop names the build agent and neither audit agent: both audits still run with no notice"


@ah_timed
def _ah_gone_no_report_opens():
    """RED: a background agent's own terminal notice with no reply opens the hold on the next call."""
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
    return (False, why) if why else (True, "a terminal notice with no reply opens the hold on the next call")


@ah_timed
def _ah_old_spawn_opens():
    """RED: a spawn older than the hold cap opens the hold on the next call, with no reply in the transcript."""
    lines = [ah_spawn("t1", AH_OLD)]
    folder, cfg, where, flag, why = ah_setup("old", lines)
    if why:
        return False, why
    why = ah_spawn_held(folder, cfg, where, flag)
    if why:
        return False, why
    why = ah_opened(folder, cfg, where, flag)
    return (False, why) if why else (True, "a spawn older than the hold cap opens the hold on the next call")


@ah_timed
def _ah_unreadable_transcript_keeps_flag():
    """RED: a transcript that cannot be read is unknown, not a reply: the next call is let through, the audit flag stays
    on disk, the rewrite flag is set (the Stop's baseline check runs once the transcript reads), and the guard says on
    stderr that the hold is unknown."""
    folder, cfg, where, flag, why = ah_setup("unreadable", None)
    if why:
        return False, why
    why = ah_spawn_held(folder, cfg, where, flag)
    if why:
        return False, why
    proc = ca_call(folder, cfg, "Bash", CA_BASH, where, None, CA_TRANSCRIPT)
    why = ov_want(*_decision(proc), "allow", AH_RULE)
    if why:
        return False, "the call with an unreadable transcript was not let through: %s" % why
    if not os.path.isfile(flag):
        return False, "an unreadable transcript cleared the audit flag"
    if not os.path.isfile(ah_paths(cfg)["rewrite"]):
        return False, "an unreadable transcript did not set the rewrite flag, so the Stop's baseline check never runs"
    if "cannot be read" not in (proc.stderr or ""):
        return False, "the guard does not say on stderr that the transcript cannot be read: %r" % (proc.stderr or "")[:120]
    return True, "an unreadable transcript keeps the audit flag, sets the rewrite flag, and says so on stderr"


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
def _ah_held_refusal_names_expiry():
    """RED: the held refusal names when the hold opens (the spawn time plus the cap), in US Central."""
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
    cap = getattr(_hu_reread(), "AUDIT_HOLD_CAP_SECONDS", None)
    if cap is None:
        return False, "reread_check names no AUDIT_HOLD_CAP_SECONDS, so the hold cannot name when it opens"
    import local_time
    spawned = datetime(2026, 11, 30, 18, 0, 0, tzinfo=timezone.utc) - timedelta(minutes=AH_RUNNING)
    want = local_time.central_hhmm(spawned + timedelta(seconds=cap))
    if want not in got[1]:
        return False, "the held refusal does not name when the hold opens (%s): %s" % (want, got[1][:160])
    return True, "the held refusal names when the hold opens, %s, in US Central" % want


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


AH_CHECKS = (
    ("compaction-audit hold: a running Audit: spawn holds the flag, and Bash is refused until its agent ends",
     _ah_held_refuses_bash),
    ("compaction-audit hold: the held refusal says the audit-brief command runs alone, in its own call: not chained",
     _ah_held_refusal_says_alone),
    ("compaction-audit hold: while the agent runs, a Read, the helper command, a disk cleanup and a second Audit: spawn pass",
     _ah_held_allows_read_helper_cleanup_respawn),
    ("compaction-audit hold: a parsed reply clears the hold, the flag goes and the rewrite flag is set",
     _ah_report_clears_and_sets_rewrite),
    ("compaction-audit hold: past the hold cap, Stop names neither audit agent as a live job while both still run",
     _ah_stop_past_cap_audit_agents_not_demanded),
    ("compaction-audit hold: Stop blocks while the audit is owed and prints nothing while its agent runs",
     _ah_stop_passes_while_held),
    ("compaction-audit hold: after the report, Stop runs the rewrite check and blocks on a MISSING token",
     _ah_stop_with_report_runs_rewrite_check),
    ("compaction-audit hold: a background agent's terminal notice with no reply opens the hold on the next call",
     _ah_gone_no_report_opens),
    ("compaction-audit hold: a spawn older than the hold cap opens the hold on the next call",
     _ah_old_spawn_opens),
    ("compaction-audit hold: an unreadable transcript keeps the audit flag, sets the rewrite flag, and says so on stderr",
     _ah_unreadable_transcript_keeps_flag),
    ("compaction-audit hold: a denied Audit: spawn owes the audit again, and the next call names the remedy",
     _ah_denied_spawn_reowes),
    ("compaction-audit hold: a report from before the last compact_boundary does not clear a newer hold",
     _ah_old_compaction_report_ignored),
    ("compaction-audit hold: a call made inside an agent is never held",
     _ah_agent_call_never_held),
    ("compaction-audit hold: pin, a payload with no transcript_path clears at the spawn as before",
     _ah_no_transcript_path_clears_at_spawn),
    ("compaction-audit hold: the held refusal names when the hold opens, in US Central",
     _ah_held_refusal_names_expiry),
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
)
# Joined like section 43700's log checks: LOG_CHECKS directly, each label's family set on LOG_FAMILY.
LOG_CHECKS = LOG_CHECKS + AH_CHECKS
for _label, _check in AH_CHECKS:
    LOG_FAMILY[_label] = FAMILY
