# section 43741
FAMILY = "compaction-audit"
# The audit hold (decision precompact-handoff, item 16). An Audit: spawn no longer clears the audit flag at once: it marks
# the flag `sent`, and the flag stays on disk while the audit agent runs. The next call reads the spawn's own transcript
# record (the newest Audit: spawn after the last compact_boundary). A reply, or a terminal notice for the spawn's own
# background agent, or an old or unreadable record, clears the flag and sets the rewrite flag. A spawn that still runs
# holds every call but the helper command, the disk cleanup, another Audit: spawn, and an Edit or Write of this session's
# own inbox file (local_time.inbox_paths). The inbox Stop check needs that one write, or the two deadlock. The refusal
# tells the session to end its turn. A spawn that was denied owes the audit again.
# The cases run the real guard as a subprocess (ca_call), and reread_check's --stop and its file hooks (ca_hook, ca_stop).
# Every case runs on a synthetic clock: LOCAL_TIME_NOW, which local_time.clock() reads. Each case's first step asserts that
# the flag holds right after the spawn (ah_spawn_held): a guard that clears the flag in the spawn's own call fails it.
# Helpers: ca_copy, ca_config, ca_owed, ca_call, ca_hook, ca_crash_line, CA_* (section 43700); _decision, ov_want (35642,
# 36421); hu_config (37949); _hu_reread (37949); cd_call, CD_FULL, CD_SWEEP (43721).
AH_RULE = "compaction-audit"
AH_HANDOFF_RULE = "handoff-unread"
AH_NOW = "2026-11-30T18:00:00+00:00"        # LOCAL_TIME_NOW for every case
AH_BASE = datetime(2026, 11, 30, 18, 0, 0)  # the same instant, naive, as the transcript stamps are cut from it
AH_RUNNING = 1                              # minutes before AH_NOW: a spawn well inside the hold cap
AH_OLD = 240                                # minutes before AH_NOW: a spawn past any hold cap
AH_AGENT = "a7f3c9e10b2d4e58"               # a background agent's id, as the launch result names it
AH_HELD = "end your turn"                   # the held refusal's words (guard_handoff.COMPACTION_AUDIT_HELD_REASON)
AH_REPLY = "MISSING\n- `#40001` open PR with no line in the handoff\nDONE\n- `#40002` merged\n"
AH_HANDOFF = "\n".join(["# Handoff", "", "## Goal", "Fix the handoff after the audit.", "", "## Open",
                        "- `#40002` line", "- `#40003` line", ""])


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


def ah_held_refusal(folder, cfg, where, tool="Bash", tool_input=CA_BASH):
    """A call while the spawn runs is refused by compaction-audit, and the refusal says to end the turn. -> why."""
    got = ah_call(folder, cfg, where, tool, tool_input)
    why = ov_want(got[0], got[1], "deny", AH_RULE)
    if why:
        return "the %s call while the audit agent runs: %s" % (tool, why)
    if AH_HELD not in got[1].lower():
        return "the refusal of the %s call while the audit agent runs does not say to %s: %s" % (tool, AH_HELD, got[1][:120])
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
    helper = 'python3 "%s" --audit-brief --handoff "%s"' % (os.path.join(folder, "hooks", "precompact_handoff.py"), handoff)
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
    lines = [ah_spawn("t1", AH_RUNNING)]
    folder, cfg, where, flag, why = ah_setup("report", lines)
    if why:
        return False, why
    why = ah_spawn_held(folder, cfg, where, flag)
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


@ah_timed
def _ah_gone_no_report_opens():
    """RED: a background agent's own terminal notice with no reply opens the hold on the next call."""
    lines = [ah_spawn("t1", AH_RUNNING), ah_launch("t1", AH_AGENT, AH_RUNNING)]
    folder, cfg, where, flag, why = ah_setup("gone", lines)
    if why:
        return False, why
    why = ah_spawn_held(folder, cfg, where, flag)
    if why:
        return False, why
    ah_write_transcript(where, lines + [ah_notice(AH_AGENT, 0)])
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
def _ah_unreadable_transcript_opens():
    """RED: a transcript that cannot be read opens the hold on the next call."""
    folder, cfg, where, flag, why = ah_setup("unreadable", None)
    if why:
        return False, why
    why = ah_spawn_held(folder, cfg, where, flag)
    if why:
        return False, why
    why = ah_opened(folder, cfg, where, flag)
    return (False, why) if why else (True, "an unreadable transcript opens the hold on the next call")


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
def _ah_rewrite_after_report_sets_read_flag():
    """RED (R5): the session's own rewrite after the report sets the read flag: the next call is refused until a whole Read."""
    folder, cfg, where, handoff, why = ah_rewrite_flow("r5-set", [ah_spawn("t1", AH_RUNNING)])
    if why:
        return False, why
    if not os.path.isfile(ah_paths(cfg)["reread"]):
        return False, "the session's rewrite after the report set no read flag, so the rewritten handoff is not read"
    got = ah_call(folder, cfg, where, "Bash", CA_BASH)
    why = ov_want(got[0], got[1], "deny", AH_HANDOFF_RULE)
    if why:
        return False, "the call after the rewrite was not held until the handoff is read: %s" % why
    return True, "the session's rewrite after the report sets the read flag, and the next call waits for a read"


@ah_timed
def _ah_second_rewrite_same_window_sets_no_flag():
    """RED (R5): a second rewrite in the same window does not set the read flag again: one whole Read, then no hold."""
    folder, cfg, where, handoff, why = ah_rewrite_flow("r5-second", [ah_spawn("t1", AH_RUNNING)])
    if why:
        return False, why
    if not os.path.isfile(ah_paths(cfg)["reread"]):
        return False, "the first rewrite after the report set no read flag"
    read = ah_read_whole(folder, cfg, handoff)
    if read.returncode != 0 or os.path.isfile(ah_paths(cfg)["reread"]):
        return False, "a whole Read of the rewritten handoff did not clear the read flag"
    wrote = ah_call(folder, cfg, where, "Write", {"file_path": handoff, "content": AH_HANDOFF + "- `#40004` line\n"})
    why = ov_want(wrote[0], wrote[1], "allow", AH_RULE)
    if why:
        return False, "a second rewrite in the same window was refused: %s" % why
    write(handoff, AH_HANDOFF + "- `#40004` line\n")
    if os.path.isfile(ah_paths(cfg)["reread"]):
        return False, "a second rewrite in the same window set the read flag again"
    return True, "a second rewrite in the same window sets no read flag; one whole Read is the only read owed"


@ah_timed
def _ah_partial_read_keeps_read_flag():
    """RED (R5): a partial Read of the rewritten handoff does not clear the read flag; the whole Read does."""
    folder, cfg, where, handoff, why = ah_rewrite_flow("r5-partial", [ah_spawn("t1", AH_RUNNING)])
    if why:
        return False, why
    if not os.path.isfile(ah_paths(cfg)["reread"]):
        return False, "the session's rewrite after the report set no read flag"
    part = ah_read_whole(folder, cfg, handoff, offset=1, limit=1)
    if part.returncode != 0 or not os.path.isfile(ah_paths(cfg)["reread"]):
        return False, "a partial Read of the rewritten handoff cleared the read flag"
    whole = ah_read_whole(folder, cfg, handoff)
    if whole.returncode != 0 or os.path.isfile(ah_paths(cfg)["reread"]):
        return False, "the whole Read after the partial one did not clear the read flag"
    return True, "a partial Read keeps the read flag; the whole Read clears it"


@ah_timed
def _ah_failopen_rewrite_one_read():
    """RED (R5): a rewrite the guard fails open on still sets the read flag once, and one whole Read ends the wait."""
    folder, why = ah_crash_copy()
    if why:
        return False, why
    folder, cfg, where, handoff, why = ah_rewrite_flow("r5-failopen", [ah_spawn("t1", AH_RUNNING)], folder=folder)
    if why:
        return False, why
    if not ca_crash_line(cfg):
        return False, "setup: the injected crash did not run on the rewrite, so the fail-open path is not tested"
    if not os.path.isfile(ah_paths(cfg)["reread"]):
        return False, "a rewrite that failed open set no read flag, so the rewritten handoff is not read"
    read = ah_read_whole(folder, cfg, handoff)
    if read.returncode != 0 or os.path.isfile(ah_paths(cfg)["reread"]):
        return False, "one whole Read did not clear the read flag after the fail-open rewrite"
    got = ah_call(folder, cfg, where, "Bash", CA_BASH)
    why = ov_want(got[0], got[1], "allow", AH_RULE)
    if why:
        return False, "the call after the one whole Read was not allowed: %s" % why
    return True, "a fail-open rewrite sets the read flag once, and one whole Read ends the wait"


AH_OTHER = "5d1e8c4a-0000-4000-8000-00000000b0b2"   # another session's id: its inbox is not this session's
AH_INBOX_TEXT = "# Inbox\n"


def ah_inbox_paths(cfg, sid=CA_SID):
    """(inbox, turn state) of a session under the config folder, or None: local_time.inbox_paths, the one home of these."""
    import local_time
    with hu_config(cfg):
        return local_time.inbox_paths(sid)


def ah_inbox_held(name):
    """The inbox cases' setup: an Audit: spawn that runs, so the hold holds, and this session's inbox file on disk. The
    inbox must sit in the handoff's folder. -> (folder, cfg, where, why)."""
    folder, cfg, where, flag, why = ah_setup(name, [ah_spawn("t1", AH_RUNNING)])
    if why:
        return None, None, None, why
    why = ah_spawn_held(folder, cfg, where, flag)
    if why:
        return None, None, None, why
    paths = ah_inbox_paths(cfg)
    if paths is None or os.path.dirname(paths[0]) != os.path.dirname(ah_paths(cfg)["handoff"]):
        return None, None, None, "setup: the session's inbox is not in the handoff's folder: %r" % (paths,)
    write(paths[0], AH_INBOX_TEXT)
    return folder, cfg, where, ""


@ah_timed
def _ah_held_own_inbox_edit_passes():
    """RED: while the audit agent runs, an Edit of this session's own inbox passes, and the hold still holds after it: the
    next Bash call is refused. The hold yields for that one act only."""
    folder, cfg, where, why = ah_inbox_held("inbox-edit")
    if why:
        return False, why
    inbox = ah_inbox_paths(cfg)[0]
    got = ah_call(folder, cfg, where, "Edit",
                  {"file_path": inbox, "old_string": "# Inbox", "new_string": "# Inbox\n- item"})
    why = ov_want(got[0], got[1], "allow", AH_RULE)
    if why:
        return False, "an Edit of the session's own inbox while the audit agent runs was not allowed: %s" % why
    why = ah_held_refusal(folder, cfg, where)
    if why:
        return False, "after the inbox Edit, the hold no longer holds: " + why
    return True, "while the audit agent runs, an Edit of the session's own inbox passes, and Bash is still refused"


@ah_timed
def _ah_held_own_inbox_write_passes():
    """RED: while the audit agent runs, a Write of this session's own inbox passes, and the hold still holds after it."""
    folder, cfg, where, why = ah_inbox_held("inbox-write")
    if why:
        return False, why
    inbox = ah_inbox_paths(cfg)[0]
    got = ah_call(folder, cfg, where, "Write", {"file_path": inbox, "content": AH_INBOX_TEXT + "- item\n"})
    why = ov_want(got[0], got[1], "allow", AH_RULE)
    if why:
        return False, "a Write of the session's own inbox while the audit agent runs was not allowed: %s" % why
    why = ah_held_refusal(folder, cfg, where)
    if why:
        return False, "after the inbox Write, the hold no longer holds: " + why
    return True, "while the audit agent runs, a Write of the session's own inbox passes, and Bash is still refused"


@ah_timed
def _ah_held_other_inbox_write_refused():
    """Control: while the audit agent runs, a Write of another session's inbox is refused: the exception is this session's
    own file, by its exact path."""
    folder, cfg, where, why = ah_inbox_held("inbox-other")
    if why:
        return False, why
    other = ah_inbox_paths(cfg, AH_OTHER)[0]
    why = ah_held_refusal(folder, cfg, where, "Write", {"file_path": other, "content": AH_INBOX_TEXT})
    return (False, why) if why else (True, "while the audit agent runs, a Write of another session's inbox is refused")


@ah_timed
def _ah_held_inbox_turns_edit_refused():
    """Control: while the audit agent runs, an Edit of this session's inbox turn-state file is refused."""
    folder, cfg, where, why = ah_inbox_held("inbox-turns")
    if why:
        return False, why
    turns = ah_inbox_paths(cfg)[1]
    why = ah_held_refusal(folder, cfg, where, "Edit", {"file_path": turns, "old_string": "1", "new_string": "2"})
    return (False, why) if why else (True, "while the audit agent runs, an Edit of the session's inbox turn file is refused")


@ah_timed
def _ah_held_handoff_edit_refused():
    """Control: while the audit agent runs, an Edit of this session's handoff is refused: the hold does not open the handoff."""
    folder, cfg, where, why = ah_inbox_held("inbox-handoff")
    if why:
        return False, why
    handoff = ah_paths(cfg)["handoff"]
    why = ah_held_refusal(folder, cfg, where, "Edit",
                          {"file_path": handoff, "old_string": "# Handoff", "new_string": "# Handoff\n"})
    return (False, why) if why else (True, "while the audit agent runs, an Edit of the session's handoff is refused")


@ah_timed
def _ah_held_bash_inbox_append_refused():
    """Control: while the audit agent runs, a Bash append to this session's own inbox is refused: the exception is one
    Edit or Write, not a shell write to the file."""
    folder, cfg, where, why = ah_inbox_held("inbox-bash")
    if why:
        return False, why
    inbox = ah_inbox_paths(cfg)[0]
    why = ah_held_refusal(folder, cfg, where, "Bash", {"command": 'echo x >> "%s"' % inbox})
    return (False, why) if why else (True, "while the audit agent runs, a Bash append to the session's own inbox is refused")


@ah_timed
def _ah_held_repo_file_edit_refused():
    """Control: while the audit agent runs, an Edit of a repo file is refused."""
    folder, cfg, where, why = ah_inbox_held("inbox-repo")
    if why:
        return False, why
    repo_file = os.path.join(folder, "hooks", "guard.py")
    why = ah_held_refusal(folder, cfg, where, "Edit", {"file_path": repo_file, "old_string": "a", "new_string": "b"})
    return (False, why) if why else (True, "while the audit agent runs, an Edit of a repo file is refused")


@ah_timed
def _ah_held_same_name_elsewhere_edit_refused():
    """Control: while the audit agent runs, an Edit of a file named like this session's inbox, in another folder, is
    refused: the exception is the inbox's exact path, not its basename."""
    folder, cfg, where, why = ah_inbox_held("inbox-basename")
    if why:
        return False, why
    elsewhere = os.path.join(where, CA_SID + ".inbox.md")
    why = ah_held_refusal(folder, cfg, where, "Edit", {"file_path": elsewhere, "old_string": "a", "new_string": "b"})
    return (False, why) if why else (True, "while the audit agent runs, an Edit of a same-named file elsewhere is refused")


@ah_timed
def _ah_unheld_own_inbox_passes():
    """Control: with no audit held, an Edit and a Write of this session's own inbox pass, as they do today."""
    folder = ca_copy("intact", drop_layout=False)
    cfg = ca_config("inbox-unheld", None)
    where = os.path.join(ROOT, "audit-hold", "inbox-unheld")
    os.makedirs(where, exist_ok=True)
    paths = ah_inbox_paths(cfg)
    if paths is None:
        return False, "setup: the session's inbox path cannot be built"
    write(paths[0], AH_INBOX_TEXT)
    got = ah_call(folder, cfg, where, "Edit",
                  {"file_path": paths[0], "old_string": "# Inbox", "new_string": "# Inbox\n- item"})
    why = ov_want(got[0], got[1], "allow", AH_RULE)
    if why:
        return False, "an Edit of the session's own inbox with no audit held was not allowed: %s" % why
    got = ah_call(folder, cfg, where, "Write", {"file_path": paths[0], "content": AH_INBOX_TEXT + "- item\n"})
    why = ov_want(got[0], got[1], "allow", AH_RULE)
    if why:
        return False, "a Write of the session's own inbox with no audit held was not allowed: %s" % why
    return True, "with no audit held, an Edit and a Write of the session's own inbox pass"


AH_CHECKS = (
    ("compaction-audit hold: a running Audit: spawn holds the flag, and Bash is refused until its agent ends",
     _ah_held_refuses_bash),
    ("compaction-audit hold: while the agent runs, a Read, the helper command, a disk cleanup and a second Audit: spawn pass",
     _ah_held_allows_read_helper_cleanup_respawn),
    ("compaction-audit hold: a parsed reply clears the hold, the flag goes and the rewrite flag is set",
     _ah_report_clears_and_sets_rewrite),
    ("compaction-audit hold: Stop blocks while the audit is owed and prints nothing while its agent runs",
     _ah_stop_passes_while_held),
    ("compaction-audit hold: after the report, Stop runs the rewrite check and blocks on a MISSING token",
     _ah_stop_with_report_runs_rewrite_check),
    ("compaction-audit hold: a background agent's terminal notice with no reply opens the hold on the next call",
     _ah_gone_no_report_opens),
    ("compaction-audit hold: a spawn older than the hold cap opens the hold on the next call",
     _ah_old_spawn_opens),
    ("compaction-audit hold: an unreadable transcript opens the hold on the next call",
     _ah_unreadable_transcript_opens),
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
    ("compaction-audit hold R5: the session's rewrite after the report sets the read flag",
     _ah_rewrite_after_report_sets_read_flag),
    ("compaction-audit hold R5: a second rewrite in the same window sets no read flag",
     _ah_second_rewrite_same_window_sets_no_flag),
    ("compaction-audit hold R5: a partial Read of the rewritten handoff keeps the read flag",
     _ah_partial_read_keeps_read_flag),
    ("compaction-audit hold R5: a rewrite that fails open still sets the read flag once",
     _ah_failopen_rewrite_one_read),
    ("compaction-audit hold inbox: an Edit of this session's own inbox passes while the agent runs, and Bash stays refused",
     _ah_held_own_inbox_edit_passes),
    ("compaction-audit hold inbox: a Write of this session's own inbox passes while the agent runs, and Bash stays refused",
     _ah_held_own_inbox_write_passes),
    ("compaction-audit hold inbox: a Write of another session's inbox is refused while the agent runs",
     _ah_held_other_inbox_write_refused),
    ("compaction-audit hold inbox: an Edit of the session's inbox turn file is refused while the agent runs",
     _ah_held_inbox_turns_edit_refused),
    ("compaction-audit hold inbox: an Edit of the session's handoff is refused while the agent runs",
     _ah_held_handoff_edit_refused),
    ("compaction-audit hold inbox: a Bash append to the session's own inbox is refused while the agent runs",
     _ah_held_bash_inbox_append_refused),
    ("compaction-audit hold inbox: an Edit of a repo file is refused while the agent runs",
     _ah_held_repo_file_edit_refused),
    ("compaction-audit hold inbox: an Edit of a same-named file outside the handoffs folder is refused while the agent runs",
     _ah_held_same_name_elsewhere_edit_refused),
    ("compaction-audit hold inbox: with no audit held, an Edit and a Write of the session's own inbox pass",
     _ah_unheld_own_inbox_passes),
)
# Joined like section 43700's log checks: LOG_CHECKS directly, each label's family set on LOG_FAMILY.
LOG_CHECKS = LOG_CHECKS + AH_CHECKS
for _label, _check in AH_CHECKS:
    LOG_FAMILY[_label] = FAMILY
