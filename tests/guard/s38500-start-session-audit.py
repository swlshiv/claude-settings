# section 38500
FAMILY = "start-session-audit"
import shared_names  # the lane tag and the Grant reader: the one home, hooks/shared_names.py
# ---- The start-session audit (roadmap step start-session-not-pretooluse). settings.json does not route start_session to
# PreToolUse: a PreToolUse matcher that covers it makes the desktop app show the "Allow Claude to start the session?"
# card on every start, even in Bypass (anthropics/claude-code#103832). The start checks run after the call instead.
# The one PostToolUse command that settings.json names for start_session runs the handoff-unread read, and flags a start
# that names no model: the started session refuses its first prompt, so the coordinator restarts it with a model (owner,
# 22:27-22:29 CST Dec 4). It flags no model name: a Haiku start prints nothing (no guard on the model floor). A bad start prints PostToolUse additionalContext that tells
# the calling session to stop the new session with interrupt_session or archive_session. A start that passes prints
# nothing. A silence case also runs the same start with an unread handoff, so a dead hook cannot pass as silent.
# Each case runs the hook file that command names, as the harness runs it: the payload on stdin, the config folder in
# CLAUDE_CONFIG_DIR. A case first reads the wiring, so a missing audit fails on that named cause, never on a crash.

AUDIT_TOOL = "mcp__ccd_session__start_session"
AUDIT_LANE_TOOL = "mcp__start-lane__start_lane"  # the start-lane mod's start (mods/start-lane registers this name)
# The text the start-lane mod answers a refused start with: an error result, { deny }, that holds the app's own words.
START_LANE_REFUSAL = ("Not started: The user is working over Remote Control, and this turn didn't begin with a message "
                      "from them.")
AUDIT_STOP_LINE = ("interrupt_session", "archive_session")
AUDIT_SETTINGS = os.path.join(REPO, "settings.json")


def post_tool_covers(matcher, tool):
    """True when a settings.json matcher covers `tool`, read as the harness reads one: an absent or empty matcher and
    "*" cover every tool, and any other matcher is a regex that matches the whole name or a part of it. The PreToolUse
    form lives in lint/test_settings_matcher.py, a separate runner, so this copy reads the PostToolUse entries here."""
    if matcher in (None, "", "*"):
        return True
    return re.fullmatch(matcher, tool) is not None or re.search(matcher, tool) is not None


def audit_commands(tool=AUDIT_TOOL):
    """The command of each PostToolUse command hook whose matcher covers the start `tool`, read from settings.json."""
    with open(AUDIT_SETTINGS, encoding="utf-8") as handle:
        entries = json.load(handle)["hooks"].get("PostToolUse", [])
    commands = []
    for entry in entries:
        if post_tool_covers(entry.get("matcher"), tool):
            commands += [h.get("command", "") for h in entry.get("hooks", []) if h.get("type") == "command"]
    return commands


def audit_hook_file(tool=AUDIT_TOOL):
    """(path, "") for the one hook file the PostToolUse command for the start `tool` runs, else (None, the reason)."""
    commands = audit_commands(tool)
    if len(commands) != 1:
        return None, "%d PostToolUse command(s) cover %s in settings.json, want one" % (len(commands), tool)
    named = re.search(r"hooks/([A-Za-z0-9_.-]+\.py)", commands[0])
    if not named:
        return None, "the PostToolUse command for %s names no hooks/<file>.py" % tool
    return os.path.join(REPO, "hooks", named.group(1)), ""


def audit_wrapper_blocking(module):
    """A `-c` wrapper that makes `import <module>` fail, as a broken module file would: sys.modules holds None for it,
    so the import raises. The hook file runs as __main__ after it, with the same stdin."""
    return ("import sys, runpy; sys.modules[%r] = None; sys.argv = sys.argv[1:]; "
            "runpy.run_path(sys.argv[0], run_name='__main__')" % module)


def audit_text(stdin_text, state, wrapper=None, tool=AUDIT_TOOL):
    """(stdout, "") from the audit hook file on one stdin text, with `state` as the config folder, else ("", the reason).
    A nonzero exit is a reason too, so a crash never reads as silence."""
    path, reason = audit_hook_file(tool)
    if path is None:
        return "", reason
    env = dict(os.environ)
    env.pop("CLAUDE_CODE_REMOTE", None)
    env.pop("CLAUDE_CODE_SESSION_ID", None)
    env["CLAUDE_CONFIG_DIR"] = state
    command = [sys.executable, path] if wrapper is None else [sys.executable, "-c", wrapper, path]
    result = subprocess.run(command, input=stdin_text, capture_output=True, text=True, env=env, timeout=60)
    if result.returncode != 0:
        return "", "the audit exited %d: %s" % (result.returncode, result.stderr.strip()[-120:])
    return result.stdout, ""


def audit_run(payload, state):
    return audit_text(json.dumps(payload), state, tool=payload.get("tool_name", AUDIT_TOOL))


def audit_payload(model, response="session started", tool=AUDIT_TOOL):
    """The PostToolUse payload of a call to the start `tool` (the desktop start_session by default) that names `model`, with
    `response` as its tool_response; a None model leaves the field out."""
    tool_input = {"initiation": "user_asked", "prompt": "x"}
    if model is not None:
        tool_input["model"] = model
    return {"hook_event_name": "PostToolUse", "session_id": HU_SID, "cwd": ROOT,
            "tool_name": tool, "tool_input": tool_input, "tool_response": response}


def audit_start(model, state, response="session started", tool=AUDIT_TOOL):
    return audit_run(audit_payload(model, response, tool), state)


def audit_context(stdout):
    """(additionalContext, "") for the PostToolUse JSON the audit printed, ("", "") for silence, else ("", the reason)."""
    if not stdout.strip():
        return "", ""
    try:
        out = json.loads(stdout)
    except ValueError:
        return "", "the audit printed text that is not JSON: %r" % stdout.strip()[:80]
    spec = out.get("hookSpecificOutput") if isinstance(out, dict) else None
    if not isinstance(spec, dict) or spec.get("hookEventName") != "PostToolUse" \
            or not isinstance(spec.get("additionalContext"), str):
        return "", "the audit's JSON has no PostToolUse hookSpecificOutput.additionalContext"
    return spec["additionalContext"], ""


def audit_folder(name):
    folder = os.path.join(ROOT, "audit-" + name)
    os.makedirs(folder, exist_ok=True)
    return folder


def audit_expect(model, folder, setup, flagged, fragments=(), response="session started", absent=(), tool=AUDIT_TOOL):
    """(ok, note) for one audit run of the start `tool`. `setup(folder)` writes the handoff state first. A flagged start must
    print additionalContext that holds each fragment and none of `absent`; an unflagged start must print nothing."""
    if setup is not None:
        setup(folder)
    stdout, reason = audit_start(model, folder, response, tool)
    return audit_judged(stdout, reason, flagged, fragments, absent)


def audit_judged(stdout, reason, flagged, fragments=(), absent=()):
    """(ok, note) for one audit run's stdout and reason, judged as audit_expect judges it."""
    if reason:
        return False, reason
    context, reason = audit_context(stdout)
    if reason:
        return False, reason
    if not flagged:
        return (not context), ("silent" if not context else "printed context: %s" % context[:80])
    if not context:
        return False, "the audit printed nothing for a start it should flag"
    named = [fragment for fragment in absent if fragment in context]
    if named:
        return False, "the audit names %r as the new session" % named[0]
    missing = [fragment for fragment in fragments if fragment not in context]
    if missing:
        return False, "the audit's context lacks %r" % missing[0]
    return True, "flagged, with the stop line"


def audit_wired_once():
    """settings.json has one PostToolUse command for each start tool, and it is the same command for both: the audit is wired
    once, and a start-lane start reaches the same audit as a desktop start."""
    for tool in (AUDIT_TOOL, AUDIT_LANE_TOOL):
        count = len(audit_commands(tool))
        if count != 1:
            return False, "%d PostToolUse command(s) cover %s in settings.json, want one" % (count, tool)
    if audit_commands(AUDIT_TOOL) != audit_commands(AUDIT_LANE_TOOL):
        return False, "the PostToolUse command for %s differs from the one for %s" % (AUDIT_LANE_TOOL, AUDIT_TOOL)
    return True, "one PostToolUse command covers %s and %s" % (AUDIT_TOOL, AUDIT_LANE_TOOL)


def audit_silent_then_flagged(model, name, tool=AUDIT_TOOL):
    """(ok, note) for one model and start `tool`: the same start is flagged with the stop line when the handoff is unread, and
    silent when it is read. The flag comes first, so a silence cannot pass from a hook that is dead."""
    ok, note = audit_expect(model, audit_folder(name + "-unread"), lambda folder: hu_files(folder, True, True), True,
                            AUDIT_STOP_LINE, tool=tool)
    if not ok:
        return False, "the unread handoff: " + note
    ok, note = audit_expect(model, audit_folder(name + "-read"), lambda folder: hu_files(folder, False, True), False,
                            tool=tool)
    if not ok:
        return False, "the read handoff: " + note
    return True, "flagged with the stop line on an unread handoff, silent on a read one"


def audit_haiku_silent():
    return audit_silent_then_flagged("haiku", "haiku")


def audit_full_haiku_id_silent():
    return audit_silent_then_flagged("claude-haiku-5-5", "haiku-id")


def audit_sonnet_silent():
    # A sonnet start is silent. The start-lane start with sonnet gets the same silence, and the flag first on an unread
    # handoff, so its silence cannot come from a hook that never runs.
    ok, note = audit_expect("sonnet", audit_folder("sonnet"), None, False)
    if not ok:
        return False, "the desktop start: " + note
    ok, note = audit_silent_then_flagged("sonnet", "lane-sonnet", AUDIT_LANE_TOOL)
    if not ok:
        return False, "the start-lane start: " + note
    return True, "a sonnet start is silent, and a start-lane sonnet start is silent on a read handoff and flagged on an unread one"


def audit_no_model_flagged():
    # A start that names no model is flagged whatever its prompt opens with, on a read handoff and on an unread one. The
    # flag says the started session refuses its first prompt and the coordinator restarts it with a model (owner, 22:27-22:29
    # CST Dec 4). The words are matched in lower case, so the flag's capitals do not matter.
    for tool, tag in ((AUDIT_TOOL, ""), (AUDIT_LANE_TOOL, "lane-")):
        for index, prompt in enumerate(("x", AUDIT_LANE_PROMPT)):
            for unread in (False, True):
                label = "%s, prompt %d, %s handoff" % (tool, index, "unread" if unread else "read")
                folder = audit_folder("no-model-%s%d-%s" % (tag, index, "unread" if unread else "read"))
                hu_files(folder, unread, True)
                payload = audit_payload(None, tool=tool)
                payload["tool_input"]["prompt"] = prompt
                stdout, reason = audit_run(payload, folder)
                if reason:
                    return False, "%s: %s" % (label, reason)
                context, reason = audit_context(stdout)
                if reason:
                    return False, "%s: %s" % (label, reason)
                if not context:
                    return False, "%s: the audit printed nothing for a start that names no model" % label
                lower = context.lower()
                for word in ("refuse", "restart", "model"):
                    if word not in lower:
                        return False, "%s: the flag for a start that names no model lacks %r" % (label, word)
    return True, "a start that names no model is flagged on a read and on an unread handoff, for each start tool, whatever its prompt opens with"


def audit_unread_handoff_flagged():
    return audit_expect("sonnet", audit_folder("unread"), lambda folder: hu_files(folder, True, True), True,
                        ("handoff",) + AUDIT_STOP_LINE)


def audit_flag_without_handoff_silent():
    # The guard's own unread case needs both files (HU_BOTH), so a flag with no handoff is read, not unread.
    return audit_expect("sonnet", audit_folder("flag-only"), lambda folder: hu_files(folder, True, False), False)


def audit_handoff_without_flag_silent():
    return audit_expect("sonnet", audit_folder("handoff-only"), lambda folder: hu_files(folder, False, True), False)


# A desktop lane start as start_session carries it: no tags field. The guard judges a lane tag on create_session only
# (decision agent-model-cap, the lane start settings; guard.py names start_session as one with no tags). So the lane reads
# from the prompt: a Grant line first, with the owner's words, then the `Lane brief:` line of a brief
# (shared_names.LANE_GRANT_MARKER, LANE_BRIEF_MARKER). The fixture must read as a lane by those readers, so a failure names
# the audit, not the fixture. The Grant line names no Opus grant. An Opus grant is the owner override, read from
# CLAUDE_CONFIG_DIR (decision owner-override), and each audit folder starts without one.
AUDIT_LANE_PROMPT = ("Grant: the owner said to audit the start's role and model, 2026-11-18 19:00 CST\n"
                     "Lane brief: start-session-audit. Topic: the start audit.\n\nAdd the audit cases.")


def lane_payload(model=None):
    """The PostToolUse payload of a lane start as start_session carries it: audit_payload's call, with the lane's prompt
    and no tags."""
    payload = audit_payload(model)
    payload["tool_input"]["prompt"] = AUDIT_LANE_PROMPT
    return payload


def lane_reads(tool_input):
    """True when the start reads as a lane from its prompt: no tags field, a Grant line first with the owner's words, and
    a Lane brief line next."""
    if "tags" in tool_input:
        return False
    lines = [ln.strip() for ln in str(tool_input.get("prompt", "")).splitlines() if ln.strip()]
    return (len(lines) > 1 and shared_names.grant_line_holds_words(lines[0])
            and lines[1].startswith(shared_names.LANE_BRIEF_MARKER))


def lane_expect(model, folder, flagged, fragments=()):
    payload = lane_payload(model)
    if not lane_reads(payload["tool_input"]):
        return False, "the lane fixture does not read as a lane start (no tags, a Grant line, a Lane brief line)"
    stdout, reason = audit_run(payload, folder)
    return audit_judged(stdout, reason, flagged, fragments)


def audit_lane_no_model_flagged():
    return lane_expect(None, audit_folder("lane-no-model"), True, ("lane", "model") + AUDIT_STOP_LINE)


def audit_lane_sonnet_silent():
    # Control: the same lane start with the model named passes, so the flag above turns on the missing model alone.
    return lane_expect("sonnet", audit_folder("lane-sonnet"), False)


def audit_lane_opus_flagged():
    return lane_expect("opus", audit_folder("lane-opus"), True, ("opus",) + AUDIT_STOP_LINE)


def audit_lane_fable_flagged():
    # One rule for Opus and Fable: a lane start that names Fable with no owner grant for Fable is flagged too.
    return lane_expect("fable", audit_folder("lane-fable"), True, ("fable",) + AUDIT_STOP_LINE)


# The guard's Opus spawn refusal lifts on a live timed `override 2h`: override.take, for rule OPUS_RULE, reads the timed
# file first. The audit's lane Opus check reads only the Opus override file (override._take_opus), so it must agree with
# take() on the same override. This probe is a child process, as the hook runs: the config folder and the clock are set
# in its env. It answers for both readers in one run, so the scope (take() lifts) is judged before the subject (the audit).
OPUS_LANE_PROBE = (
    "import json, sys\n"
    "sys.path.insert(0, sys.argv[1])\n"
    "import override, start_session_audit\n"
    "lifted = override.take(sys.argv[2], None, override.now(), rule=override.OPUS_RULE,\n"
    "                       spawn_role='general-purpose', cwd=sys.argv[3])\n"
    "flagged = start_session_audit.lane_opus_without_grant({'session_id': sys.argv[2]})\n"
    "print(json.dumps({'lifted': lifted, 'flagged': flagged}))\n"
)


def opus_lane_probe(folder, seconds):
    """(lifted, flagged, reason) for the session HU_SID in `folder` at OV_T0 + seconds: `lifted` is what override.take
    returns for an Opus spawn (None when nothing lifts), `flagged` is what the audit's lane Opus check returns."""
    env = dict(os.environ)
    for key in ("CLAUDE_CODE_REMOTE", "CLAUDE_CODE_SESSION_ID", "CS_SESSION_ROLE"):
        env.pop(key, None)
    env["CLAUDE_CONFIG_DIR"] = folder
    env["LOCAL_TIME_NOW"] = ov_clock(seconds)
    run = subprocess.run([sys.executable, "-c", OPUS_LANE_PROBE, os.path.join(REPO, "hooks"), HU_SID, folder],
                         capture_output=True, text=True, env=env, timeout=60)
    if run.returncode != 0:
        return None, None, "the probe exited %d: %s" % (run.returncode, run.stderr.strip()[-120:])
    got = json.loads(run.stdout)
    return got["lifted"], got["flagged"], ""


def audit_opus_lane_timed_override_silent():
    # Scope: the timed override is written by override.grant, and take() lifts it. Subject: the audit does not flag it.
    folder = audit_folder("opus-lane-timed")
    note = ov_type(folder, HU_SID, "override 2h", 0)
    if note:
        return False, "the scope: the override was not written by override.grant (%s)" % note
    lifted, flagged, reason = opus_lane_probe(folder, 60)
    if reason:
        return False, reason
    if lifted is None:
        return False, "the scope: take() does not lift the live timed override, so the audit has nothing to agree with"
    if flagged:
        return False, "the audit flags an Opus lane start that a live timed override lifts"
    return True, "a live timed override lifts the Opus lane start, as take() does, and the audit does not flag it"


def audit_opus_lane_no_override_flags():
    # Control: with no override, take() lifts nothing and the audit flags the same Opus lane start, so the silence above
    # comes from the override alone.
    lifted, flagged, reason = opus_lane_probe(audit_folder("opus-lane-none"), 60)
    if reason:
        return False, reason
    if lifted is not None:
        return False, "the scope: take() lifts an Opus spawn with no override in the folder"
    if not flagged:
        return False, "the audit does not flag an Opus lane start that no override lifts"
    return True, "with no override, take() lifts nothing and the audit flags the Opus lane start"


# The owner's scoped timed grant for the Opus rule (`override agent-model-cap 15m`, a grant of one rule, decision
# owner-override). take() lifts the Opus lane start on it, so the audit must not flag that start. The grant needs a recent
# refusal of its rule in the session's guard.log. The seed is an LF line stamped on the synthetic clock: the guard stamps
# the real time, which a story on OV_T0 cannot read as recent (the same clock gap as the override family).
def audit_seed_refusal(folder, rule, seconds, session=HU_SID):
    """One guard.log refusal of `rule` by `session` at OV_T0 + seconds, as the guard writes it: stamp, tool, decision, rule,
    matched text, session."""
    with open(os.path.join(folder, "guard.log"), "a", encoding="utf-8", newline="") as handle:
        handle.write("\t".join([ov_clock(seconds), "Bash", "deny", rule, "fixture matched text", session]) + "\n")


def audit_grant_file(folder, session=HU_SID):
    """The session's override file as written, or None when it is missing or unreadable."""
    try:
        with open(ov_pass_path(folder, session), encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return None


def audit_opus_lane_scoped_timed_silent():
    # Scope: the grant is a timed grant of agent-model-cap (the rule the Opus lane refusal names), and take() lifts the
    # Opus lane start on it. Subject: the audit does not flag that start.
    folder = audit_folder("opus-lane-scoped-timed")
    rule = "agent-model-cap"
    audit_seed_refusal(folder, rule, -120)
    note = ov_type(folder, HU_SID, "override %s 15m" % rule, 0)
    if note:
        return False, "the scope: the grant was not written by override.grant (%s)" % note
    body = audit_grant_file(folder) or {}
    if body.get("kind") != "timed-rule" or body.get("rule") != rule:
        return False, "the scope: the grant is kind %r, rule %r, not a timed grant of %s" % (
            body.get("kind"), body.get("rule"), rule)
    lifted, flagged, reason = opus_lane_probe(folder, 60)
    if reason:
        return False, reason
    if lifted is None:
        return False, "the scope: take() does not lift the Opus lane start on the scoped timed grant"
    if flagged:
        return False, "the audit flags an Opus lane start that the owner's scoped timed grant for %s lifts" % rule
    return True, "the owner's scoped timed grant for %s lifts the Opus lane start, and the audit does not flag it" % rule


def audit_opus_lane_other_rule_flags():
    # Control: a live scoped timed grant for another rule lifts no Opus lane start, so the audit still flags it. Without this,
    # every scoped timed grant would clear the Opus flag.
    folder = audit_folder("opus-lane-other-rule-timed")
    audit_seed_refusal(folder, "machine-wide-kill", -120)
    note = ov_type(folder, HU_SID, "override machine-wide-kill 15m", 0)
    if note:
        return False, "the scope: the grant was not written by override.grant (%s)" % note
    lifted, flagged, reason = opus_lane_probe(folder, 60)
    if reason:
        return False, reason
    if lifted is not None:
        return False, "the scope: take() lifts an Opus spawn on a timed grant for machine-wide-kill"
    if not flagged:
        return False, "the audit does not flag an Opus lane start that a timed grant for another rule does not lift"
    return True, "a timed grant for another rule lifts no Opus lane start, and the audit flags it"


def guard_module():
    import importlib.util
    spec = importlib.util.spec_from_file_location("guard_for_audit_floor", GUARD)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def audit_flags_no_model():
    # No spelling of a model name is a reason to flag, the floor's own words included. An unread handoff flags each one.
    # A start that names no model at all is audit_no_model_flagged's case, not this one.
    for index, model in enumerate(("haiku", "claude-haiku-5-5", "Claude-HAIKU-4-5", "sonnet", "opus")):
        ok, note = audit_silent_then_flagged(model, "model-%d" % index)
        if not ok:
            return False, "model %r: %s" % (model, note)
    return True, "no model name is flagged; an unread handoff flags each one, a read handoff flags none"


def floor_hit_flags_haiku_start():
    # A control: guard.floor_hit still names haiku for a start. The audit does not reuse it, so the audit's silence on a
    # Haiku start is its own choice, not a floor that has gone missing.
    verdict = guard_module().floor_hit(AUDIT_TOOL, {"model": "haiku"})
    return verdict == "haiku", "floor_hit names %r for a haiku start" % verdict


# The new session's id, named the way the session-board test's start result names it ("session_x started").
AUDIT_SESSION_ID = "session_x"
AUDIT_ID_TEXT = [{"type": "text", "text": AUDIT_SESSION_ID + " started"}]


def audit_text_silent(stdin_text, folder, wrapper=None):
    """(ok, note) for one raw stdin: silent and exit 0 is the pass. A nonzero exit is a reason, never silence."""
    stdout, reason = audit_text(stdin_text, folder, wrapper)
    if reason:
        return False, reason
    return (not stdout.strip()), ("silent, exit 0" if not stdout.strip() else "printed: %s" % stdout[:80])


def unread_handoff_setup(folder):
    """The flag and the handoff are both set, so the start is flagged on the unread handoff, never on its model."""
    hu_files(folder, True, True)


def audit_names_id_text():
    return audit_expect("sonnet", audit_folder("id-text"), unread_handoff_setup, True, (AUDIT_SESSION_ID,),
                        response=AUDIT_SESSION_ID + " started")


def audit_names_id_content_list():
    return audit_expect("sonnet", audit_folder("id-list"), unread_handoff_setup, True, (AUDIT_SESSION_ID,),
                        response=AUDIT_ID_TEXT)


def audit_names_id_content_dict():
    return audit_expect("sonnet", audit_folder("id-dict"), unread_handoff_setup, True, (AUDIT_SESSION_ID,),
                        response={"content": AUDIT_ID_TEXT})


def audit_names_id_result_dict():
    return audit_expect("sonnet", audit_folder("id-result"), unread_handoff_setup, True, (AUDIT_SESSION_ID,),
                        response={"result": {"content": AUDIT_ID_TEXT}})


def audit_no_id_says_unread():
    # The start result names no session id: the start still flags, and the flag says the id is unread.
    return audit_expect("sonnet", audit_folder("id-none"), unread_handoff_setup, True, ("id is unread",),
                        response={"content": [{"type": "text", "text": "done"}]})


def audit_field_text_no_id_unread():
    # The text holds a JSON field, not an id: the flag must not name the field as the session.
    return audit_expect("sonnet", audit_folder("field-text"), unread_handoff_setup, True, ("(id is unread)",),
                        response='{"session_id":"local_x"}', absent=("(session_id)",))


def audit_word_session_start_no_id_unread():
    # A word that starts with session_ is not an id either.
    return audit_expect("sonnet", audit_folder("word-start"), unread_handoff_setup, True, ("(id is unread)",),
                        response="session_start returned", absent=("(session_start)",))


def audit_field_text_names_real_id():
    # A field name before a real id: the flag names the id that follows, never the field.
    return audit_expect("sonnet", audit_folder("field-real-id"), unread_handoff_setup, True, ("(session_abc)",),
                        response='{"session_id":"session_abc"}', absent=("(session_id)",))


def audit_plain_text_real_id_control():
    # Control: a real id in plain text is still named.
    return audit_expect("sonnet", audit_folder("plain-real-id"), unread_handoff_setup, True, ("(session_abc)",),
                        response="session_abc started")


# A desktop start on this PC returns a local id (own_session._LOCAL_ID's shape), not a session_ id. The audit reads it too.
AUDIT_LOCAL_ID = "local_3f2c9a1e-7b4d-4e8a-9c21-5d6e0f1a2b3c"


def audit_names_local_id_text():
    return audit_expect("sonnet", audit_folder("local-id-text"), unread_handoff_setup, True,
                        ("(" + AUDIT_LOCAL_ID + ")",), response=AUDIT_LOCAL_ID + " started")


def audit_session_id_still_read_control():
    # Control: a session_ id start names its id and is not reported as unread. It is the same fixture as the local-id case
    # above, so that case's red comes from the id shape alone. The flag is judged first (audit_judged), then the new check.
    folder = audit_folder("session-id-control")
    unread_handoff_setup(folder)
    stdout, reason = audit_start("sonnet", folder, AUDIT_SESSION_ID + " started")
    ok, note = audit_judged(stdout, reason, True, ("(" + AUDIT_SESSION_ID + ")",))
    if not ok:
        return False, note
    context, _ = audit_context(stdout)
    if "id is unread" in context:
        return False, "the audit reports the session_ id as unread: %r" % context[:80]
    return True, "a session_ id start names its id, and is not reported as unread"


def audit_bad_json_silent_exit0():
    return audit_text_silent("{not json", audit_folder("bad-json"))


def audit_json_list_silent_exit0():
    return audit_text_silent("[1, 2]", audit_folder("json-list"))


def audit_silent_case(name, response, tool=AUDIT_TOOL):
    """(ok, note): a start of `tool` whose response is not a started session is silent, though its handoff is unread. The same
    handoff flags a started response first, so the silence comes from the response gate and not from a dead hook."""
    ok, note = audit_expect("sonnet", audit_folder(name + "-started"), unread_handoff_setup, True, AUDIT_STOP_LINE,
                            response=AUDIT_SESSION_ID + " started", tool=tool)
    if not ok:
        return False, "the started response: " + note
    ok, note = audit_expect("sonnet", audit_folder(name), unread_handoff_setup, False, response=response, tool=tool)
    if not ok:
        return False, "the response that is not a start: " + note
    return True, "silent on an unread handoff when the response is not a started session"


def audit_number_response_silent():
    # A tool_response that is neither text, a content list nor a dict cannot be read, so the audit says nothing.
    return audit_silent_case("num-response", 42)


def audit_import_failure_silent_exit0():
    # The handoff read cannot import. The audit says nothing and exits 0, as it does for any read it cannot make. The
    # same unread handoff flags when the read imports, so the silence comes from the failed import.
    ok, note = audit_expect("sonnet", audit_folder("import-ok"), unread_handoff_setup, True, AUDIT_STOP_LINE)
    if not ok:
        return False, "the read imports: " + note
    folder = audit_folder("import-fail")
    unread_handoff_setup(folder)
    ok, note = audit_text_silent(json.dumps(audit_payload("sonnet")), folder,
                                 wrapper=audit_wrapper_blocking("reread_check"))
    if not ok:
        return False, "the read does not import: " + note
    return True, "silent, exit 0, when the handoff read cannot import"


def audit_is_error_silent():
    return audit_silent_case("is-error",
                             {"is_error": True, "content": [{"type": "text", "text": "no such repo"}]})


def audit_isError_silent():
    return audit_silent_case("isError", {"isError": True, "result": "no such repo"})


def audit_refused_silent():
    # A desktop start the guard denied, and a start-lane start the mod answered with its refusal as { deny }: both silent.
    ok, note = audit_silent_case("deny", {"deny": "refused"})
    if not ok:
        return False, "the desktop start: " + note
    ok, note = audit_silent_case("lane-refuse", {"deny": START_LANE_REFUSAL}, tool=AUDIT_LANE_TOOL)
    if not ok:
        return False, "the start-lane refusal: " + note
    return True, "a denied start and a start-lane refusal on an unread handoff print nothing"


# A real start finds at most three reasons (reasons() adds one phrase per flag), so the long-list case sets its list in
# the wrapper. Each reason carries the filler once, so a list of `cap // len(filler) + 50` reasons is past the cap alone.
REASON_FILLER = ("a start the audit flags for this fixture, with a phrase long enough that a list of them goes past "
                 "the cap")
REASON_FORMAT = "fixture reason %03d: " + REASON_FILLER


def audit_wrapper_reasons(count):
    """A `-c` wrapper that runs the audit hook with `reasons` answering `count` fixture reasons, worded as REASON_FORMAT."""
    return ("import sys; sys.path.insert(0, %r); import start_session_audit as audit; "
            "audit.reasons = lambda payload: [%r %% i for i in range(%d)]; sys.exit(audit.main())"
            % (os.path.join(REPO, "hooks"), REASON_FORMAT, count))


def audit_reasons_context(count, name):
    """(context, "") the audit prints for a start whose reasons are `count` fixture reasons, else ("", the reason)."""
    stdout, reason = audit_text(json.dumps(audit_payload("sonnet")), audit_folder(name),
                                wrapper=audit_wrapper_reasons(count))
    if reason:
        return "", reason
    return audit_context(stdout)


def audit_stop_line_first():
    """The stop line leads a long reason list. The control: two reasons are both carried. Then the list past the cap: the
    stop line comes before the first reason, the text fits the cap, and it keeps the first reasons and says how many it
    left out."""
    import limits  # the one reader of the per-field caps (hooks/limits.py)
    cap = limits.field_cap("additionalContext")
    if cap is None:
        return False, "the scope: no enforced, verified row caps additionalContext, so there is no cap to hold the list to"
    context, reason = audit_reasons_context(2, "stop-line-control")
    if reason or not context:
        return False, "the control: two reasons printed no context (%s)" % (reason or "silent")
    missing = [REASON_FORMAT % i for i in (0, 1) if REASON_FORMAT % i not in context]
    if missing:
        return False, "the control: the two-reason context lacks %r" % missing[0][:30]
    total = cap // len(REASON_FILLER) + 50
    items = [REASON_FORMAT % i for i in range(total)]
    context, reason = audit_reasons_context(total, "stop-line-long")
    if reason or not context:
        return False, "the long list: %s" % (reason or "the audit printed nothing")
    if items[0] not in context:
        return False, "the context holds no first reason"
    stop, first = context.find(AUDIT_STOP_LINE[0]), context.find(items[0])
    if stop < 0:
        return False, "the context names no stop line"
    if stop > first:
        return False, ("the stop line comes after the first reason (at %d, the reason at %d): the remedy must lead"
                       % (stop, first))
    if len(context) > cap:
        return False, "the context is %d characters, over the cap of %d for additionalContext" % (len(context), cap)
    kept = 0
    while kept < total and items[kept] in context:
        kept += 1
    later = [item for item in items[kept + 1:] if item in context]
    if later:
        return False, "the context keeps a reason after one it left out: %r" % later[0][:30]
    if not re.search(r"\bshowing %d of %d\b" % (kept, total), context):
        return False, "the context does not say it shows %d of %d" % (kept, total)
    return True, ("the stop line leads, the text is %d characters within the cap of %d, and it keeps the first %d reasons "
                  "and says showing %d of %d" % (len(context), cap, kept, kept, total))


# A desktop proposal: start_session first proposes a session. Its result reads `Proposed "<title>" (task_id: <id>)` while the
# user sees a card, and a start that carries only proposal_id then runs that card. The card runs the proposal's arguments, so
# the audit judges such a start on the proposal's model and prompt. The audit finds the proposal in the caller's transcript:
# the result that names the task id as a whole word gives a tool_use_id, and the start_session call that id answers is the
# proposal (its input holds no proposal_id). The fixtures write that shape and read it back before each audit run.
AUDIT_PROPOSAL_ID = "task_abcd1234"
AUDIT_PROPOSAL_USE = "toolu_proposal_abcd"
AUDIT_PROPOSAL_TITLE = "Audit the proposal"
AUDIT_SHORT_ID = "task_ab"    # a task id that is a prefix of AUDIT_LONG_ID: each names only itself, never the other
AUDIT_LONG_ID = "task_abcd"


def proposal_text(task_id):
    """The result start_session gives for a proposal: its title and the task id the card runs under."""
    return 'Proposed "%s" (task_id: %s). The user sees a card to start it.' % (AUDIT_PROPOSAL_TITLE, task_id)


AUDIT_PROPOSAL_TEXT = proposal_text(AUDIT_PROPOSAL_ID)
AUDIT_REWORDED_TEXT = "The card for task %s is ready, and the user can start it from there." % AUDIT_PROPOSAL_ID
AUDIT_OTHER_TEXT = proposal_text("task_zzzz9999")


def proposal_input(model, prompt):
    """The proposal call's input: the arguments it proposed, with `model` left out when it is None."""
    tool_input = {"initiation": "user_asked", "title": AUDIT_PROPOSAL_TITLE, "prompt": prompt}
    if model is not None:
        tool_input["model"] = model
    return tool_input


def proposal_calls_setup(folder, calls):
    """Write the read handoff and the caller's transcript in `folder`: for each (tool_use_id, tool_input, text) in `calls`, a
    start_session call with that input, then its result `text`, one JSON record per line. Returns the transcript path."""
    hu_files(folder, False, True)
    path = os.path.join(folder, "caller.jsonl")
    lines = []
    for tool_use_id, tool_input, text in calls:
        lines += [role_use(tool_use_id, AUDIT_TOOL, tool_input), role_result(tool_use_id, text)]
    write(path, "".join(line + "\n" for line in lines))
    return path


def proposal_setup(folder, model, text, prompt="x"):
    """Write the read handoff and the caller's transcript in `folder`: the proposal call, then its result `text`, one JSON
    record per line. The handoff is read, so no unread-handoff flag stands in for the model's. Returns the transcript path."""
    return proposal_calls_setup(folder, [(AUDIT_PROPOSAL_USE, proposal_input(model, prompt), text)])


def result_strings(value):
    """Every string in a JSON value, decoded: a result's text as the model reads it, so a newline or tab is one character."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from result_strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from result_strings(item)


def proposal_pairing(path, proposal_id=AUDIT_PROPOSAL_ID):
    """(found, model): whether a result that names `proposal_id` as a whole word answers a start_session call in the transcript
    at `path` (a tool_use_id match), and the model that call names, None when it names none. A start call that carries
    proposal_id is no proposal, so it never pairs. The whole word keeps task_ab from naming task_abcd. The word is matched in
    the decoded text, so a newline or tab right before the id still leaves it a whole word."""
    with open(path, encoding="utf-8") as handle:
        records = [json.loads(line) for line in handle if line.strip()]
    named_id = re.compile(r"\b%s\b" % re.escape(proposal_id))
    calls, named = {}, set()
    for record in records:
        for item in (record.get("message") or {}).get("content") or []:
            if item.get("type") == "tool_use" and item.get("name") == AUDIT_TOOL and "proposal_id" not in item["input"]:
                calls[item.get("id")] = item["input"]
            elif item.get("type") == "tool_result" and any(named_id.search(text) for text in result_strings(item)):
                named.add(item.get("tool_use_id"))
    for call_id in named:
        if call_id in calls:
            return True, calls[call_id].get("model")
    return False, None


def proposal_start(folder, transcript, response=AUDIT_SESSION_ID + " started", start=None):
    """(stdout, reason) from the audit on a start whose tool_input is `start` (default: the start that carries only
    AUDIT_PROPOSAL_ID), with `transcript` as its transcript_path (None leaves the field out)."""
    if start is None:
        start = {"proposal_id": AUDIT_PROPOSAL_ID, "wake_when_done": True}
    payload = {"hook_event_name": "PostToolUse", "session_id": HU_SID, "cwd": ROOT, "tool_name": AUDIT_TOOL,
               "tool_input": start, "tool_response": response}
    if transcript is not None:
        payload["transcript_path"] = transcript
    return audit_run(payload, folder)


def proposal_judged(stdout, reason, flagged, fragments=(), absent=()):
    """audit_judged, except that a silence that breaks names the reason lines the audit printed, not the head of its context."""
    ok, note = audit_judged(stdout, reason, flagged, fragments, absent)
    context = audit_context(stdout)[0] if not reason else ""
    if ok or flagged or not context:
        return ok, note
    lines = [line for line in context.splitlines() if line.startswith("- ")]
    return False, "the audit flags the start: " + " | ".join(lines)[:200]


def proposal_expect(name, model, text, flagged, fragments=(), absent=(), prompt="x"):
    """(ok, note) for one start that carries only proposal_id, whose caller transcript (in folder `name`) holds the proposal
    with `model` (None: no model) and the result `text`. The task id must pair with a start call that names `model`, so a
    bad transcript fails on its own cause, not as a silence."""
    folder = audit_folder(name)
    path = proposal_setup(folder, model, text, prompt)
    found, named = proposal_pairing(path)
    if not found:
        return False, "the scope: the task id pairs with no start_session call in the transcript"
    if named != model:
        return False, "the scope: the task id pairs with a start_session call naming %r, want %r" % (named, model)
    stdout, reason = proposal_start(folder, path)
    return proposal_judged(stdout, reason, flagged, fragments, absent)


def audit_proposal_modeled_silent():
    # A start that carries only proposal_id is silent when its proposal names a model. The twin runs first: the same pairing
    # with no model on the proposal is flagged, so the silence cannot come from an audit that never reads the transcript.
    ok, note = proposal_expect("proposal-a-twin", None, AUDIT_PROPOSAL_TEXT, True, ("names no model",))
    if not ok:
        return False, "the flagging twin: " + note
    ok, note = proposal_expect("proposal-a", "claude-sonnet-5-5", AUDIT_PROPOSAL_TEXT, False)
    if not ok:
        return False, "the proposal that names a model: " + note
    return True, "silent for a start that carries only proposal_id when its proposal names a model, and flagged for the same pairing with none"


def audit_proposal_unmodeled_flagged():
    return proposal_expect("proposal-b", None, AUDIT_PROPOSAL_TEXT, True, ("names no model",) + AUDIT_STOP_LINE)


def audit_proposal_unread_silent():
    # A proposal the audit cannot read adds no model flag: a start with no transcript_path, or a transcript with no proposal
    # for the task id. Each silence has a flagging twin, so it comes from the unread proposal alone: an unread handoff flags
    # the same start when it has no transcript, and a proposal the transcript holds flags it with no model.
    folder = audit_folder("proposal-c-nopath-unread")
    hu_files(folder, True, True)
    stdout, reason = proposal_start(folder, None)
    ok, note = proposal_judged(stdout, reason, True, AUDIT_STOP_LINE)
    if not ok:
        return False, "the unread-handoff twin, with no transcript_path: " + note
    folder = audit_folder("proposal-c-nopath")
    hu_files(folder, False, True)
    stdout, reason = proposal_start(folder, None)
    ok, note = proposal_judged(stdout, reason, False)
    if not ok:
        return False, "the start with no transcript_path: " + note
    ok, note = proposal_expect("proposal-c-found", None, AUDIT_PROPOSAL_TEXT, True, ("names no model",))
    if not ok:
        return False, "the flagging twin, with the proposal in the transcript: " + note
    folder = audit_folder("proposal-c-other")
    path = proposal_setup(folder, None, AUDIT_OTHER_TEXT)
    if proposal_pairing(path)[0]:
        return False, "the scope: the transcript pairs the task id with a start_session call, so it holds the proposal"
    stdout, reason = proposal_start(folder, path)
    ok, note = proposal_judged(stdout, reason, False)
    if not ok:
        return False, "the transcript without the task id's proposal: " + note
    return True, ("silent when the proposal is unread (no transcript_path, or no proposal for the task id), and flagged on the "
                  "same start when the transcript holds it with no model")


def audit_proposal_opus_lane_flagged():
    # The proposal is a lane start that names Opus. The lane check reads the proposal's prompt and model, so the flag names
    # the Opus grant the card would need, not the start's missing model.
    if not lane_reads(proposal_input("claude-opus-5-5", AUDIT_LANE_PROMPT)):
        return False, "the scope: the proposal's input does not read as a lane start"
    return proposal_expect("proposal-d", "claude-opus-5-5", AUDIT_PROPOSAL_TEXT, True,
                           ("no owner grant for Opus",) + AUDIT_STOP_LINE, prompt=AUDIT_LANE_PROMPT)


def audit_proposal_reworded_silent():
    # The pairing is by the task id and tool_use_id, not by the word "Proposed": a result worded otherwise still pairs. The
    # twin with no model on the same wording is flagged, which shows the pairing reached the proposal.
    ok, note = proposal_expect("proposal-f-twin", None, AUDIT_REWORDED_TEXT, True, ("names no model",))
    if not ok:
        return False, "the flagging twin, with the reworded result: " + note
    ok, note = proposal_expect("proposal-f", "claude-sonnet-5-5", AUDIT_REWORDED_TEXT, False)
    if not ok:
        return False, "the proposal that names a model, with the reworded result: " + note
    return True, "a reworded proposal result still pairs by its task id: silent when it names a model, flagged with none"


def audit_proposal_prefix_id_flagged():
    # A task id matches as a whole word, so task_ab is not task_abcd. The transcript holds task_ab (no model, earlier) and
    # task_abcd (naming sonnet, later). The scope comes first: each id pairs with its own call. The silent twin, the start
    # of task_abcd, runs first, so its silence is measured even when task_ab's flag fails. Then task_ab's start is flagged
    # for its own proposal's missing model.
    folder = audit_folder("proposal-f1-both")
    path = proposal_calls_setup(folder, [
        ("toolu_proposal_short", proposal_input(None, "x"), proposal_text(AUDIT_SHORT_ID)),
        ("toolu_proposal_long", proposal_input("claude-sonnet-5-5", "x"), proposal_text(AUDIT_LONG_ID))])
    if proposal_pairing(path, AUDIT_SHORT_ID) != (True, None):
        return False, "the scope: task_ab does not pair with its own start_session call, which names no model"
    if proposal_pairing(path, AUDIT_LONG_ID) != (True, "claude-sonnet-5-5"):
        return False, "the scope: task_abcd does not pair with its own start_session call, which names sonnet"
    stdout, reason = proposal_start(folder, path, start={"proposal_id": AUDIT_LONG_ID})
    ok, note = proposal_judged(stdout, reason, False)
    if not ok:
        return False, "the twin, the start of task_abcd, whose proposal names sonnet: " + note
    stdout, reason = proposal_start(folder, path, start={"proposal_id": AUDIT_SHORT_ID})
    ok, note = proposal_judged(stdout, reason, True, ("names no model", AUDIT_SHORT_ID + ",") + AUDIT_STOP_LINE)
    if not ok:
        return False, "the start of task_ab, whose proposal names no model: " + note
    return True, "task_ab's start is flagged for its own proposal's missing model, and task_abcd's start is silent"


def audit_proposal_prefix_id_unread_silent():
    # The transcript holds only task_abcd (no model), so the proposal task_ab is unread and its start is silent. The flagging
    # twin is the start of task_abcd, the proposal the transcript holds, which names no model.
    folder = audit_folder("proposal-f1-unread")
    path = proposal_calls_setup(folder, [("toolu_proposal_long", proposal_input(None, "x"), proposal_text(AUDIT_LONG_ID))])
    if proposal_pairing(path, AUDIT_LONG_ID) != (True, None):
        return False, "the scope: task_abcd does not pair with its own start_session call, which names no model"
    if proposal_pairing(path, AUDIT_SHORT_ID)[0]:
        return False, "the scope: task_ab pairs with a start_session call, so the transcript holds its proposal"
    stdout, reason = proposal_start(folder, path, start={"proposal_id": AUDIT_LONG_ID})
    ok, note = proposal_judged(stdout, reason, True, ("names no model", AUDIT_LONG_ID + ",") + AUDIT_STOP_LINE)
    if not ok:
        return False, "the flagging twin, the start of task_abcd: " + note
    stdout, reason = proposal_start(folder, path, start={"proposal_id": AUDIT_SHORT_ID})
    ok, note = proposal_judged(stdout, reason, False)
    if not ok:
        return False, "the start of task_ab, whose proposal the transcript lacks: " + note
    return True, ("task_ab's start is silent when its proposal is unread, and task_abcd's start is flagged for its missing "
                  "model")


def audit_proposal_unread_opus_flagged():
    # With no proposal in the transcript, the start's own keys still judge. A lane start that names Opus with no owner grant
    # is flagged for Opus. The same lane start that names sonnet is its silent twin, and it runs first so it is measured.
    folder = audit_folder("proposal-g-opus")
    path = proposal_calls_setup(folder, [])
    if proposal_pairing(path, AUDIT_SHORT_ID)[0]:
        return False, "the scope: the transcript holds a proposal for task_ab"
    start = {"proposal_id": AUDIT_SHORT_ID, "model": "claude-opus-5-5", "prompt": AUDIT_LANE_PROMPT}
    if not lane_reads(start):
        return False, "the scope: the start does not read as a lane start"
    stdout, reason = proposal_start(folder, path, start=dict(start, model="claude-sonnet-5-5"))
    ok, note = proposal_judged(stdout, reason, False)
    if not ok:
        return False, "the twin, the same lane start naming sonnet: " + note
    stdout, reason = proposal_start(folder, path, start=start)
    ok, note = proposal_judged(stdout, reason, True, ("no owner grant for Opus",) + AUDIT_STOP_LINE)
    if not ok:
        return False, "the Opus lane start, with no proposal in the transcript: " + note
    return True, "a lane start whose proposal is unread is flagged for Opus with no owner grant, and silent for sonnet"


def audit_proposal_unread_model_key():
    # With no proposal in the transcript, the start's own keys judge. A model key left blank names no model and is flagged.
    # A start with no model key is silent: the unread proposal may name the model, so none is named here. The silent twin
    # runs first, so its silence is measured even when the blank model's flag fails.
    folder = audit_folder("proposal-g-model")
    path = proposal_calls_setup(folder, [])
    if proposal_pairing(path, AUDIT_SHORT_ID)[0]:
        return False, "the scope: the transcript holds a proposal for task_ab"
    stdout, reason = proposal_start(folder, path, start={"proposal_id": AUDIT_SHORT_ID, "wake_when_done": True})
    ok, note = proposal_judged(stdout, reason, False)
    if not ok:
        return False, "the twin, with no model key and no proposal in the transcript: " + note
    stdout, reason = proposal_start(folder, path, start={"proposal_id": AUDIT_SHORT_ID, "model": ""})
    ok, note = proposal_judged(stdout, reason, True, ("names no model", AUDIT_SHORT_ID + ",") + AUDIT_STOP_LINE)
    if not ok:
        return False, "the blank model, with no proposal in the transcript: " + note
    return True, "a blank model is flagged when the proposal is unread, and a start with no model key is silent"


def audit_proposal_newline_before_id():
    # A newline right before the task id leaves the id a whole word in the text the model reads, so the transcript holds the
    # proposal. The proposal names no model, so the start is flagged. The twin is the same result with the proposal naming
    # sonnet, which is silent.
    text = "Queued.\n" + AUDIT_PROPOSAL_ID
    ok, note = proposal_expect("proposal-h-newline", None, text, True, ("names no model",) + AUDIT_STOP_LINE)
    if not ok:
        return False, "the newline before the id, with the proposal naming no model: " + note
    ok, note = proposal_expect("proposal-h-newline-sonnet", "claude-sonnet-5-5", text, False)
    if not ok:
        return False, "the twin, the newline before the id, with the proposal naming sonnet: " + note
    return True, "a newline before the task id still pairs the proposal: flagged when it names no model, silent for sonnet"


def audit_proposal_tab_before_id():
    # A tab right before the task id is a whole-word boundary too, so the proposal that names no model is flagged.
    return proposal_expect("proposal-h-tab", None, "Queued.\t" + AUDIT_PROPOSAL_ID, True, ("names no model",) + AUDIT_STOP_LINE)


def audit_proposal_own_model_silent():
    # A start that carries proposal_id and names a model is judged on that model laid over the proposal's keys. This proposal
    # names no model, so the start's own model is the one the card runs on, and the start is silent. The flagging twin runs
    # first: the same start with no model is flagged, which shows the pairing reached the proposal.
    folder = audit_folder("proposal-i-own-model")
    path = proposal_setup(folder, None, AUDIT_PROPOSAL_TEXT)
    if proposal_pairing(path) != (True, None):
        return False, "the scope: the task id does not pair with a start_session call that names no model"
    stdout, reason = proposal_start(folder, path)
    ok, note = proposal_judged(stdout, reason, True, ("names no model",) + AUDIT_STOP_LINE)
    if not ok:
        return False, "the flagging twin, the start with no model: " + note
    start = {"proposal_id": AUDIT_PROPOSAL_ID, "model": "claude-sonnet-5-5"}
    stdout, reason = proposal_start(folder, path, start=start)
    ok, note = proposal_judged(stdout, reason, False)
    if not ok:
        return False, "the start that names sonnet, over a proposal that names none: " + note
    return True, ("a start that names a model is judged on it over a proposal that names none: silent for sonnet, flagged "
                  "for the same start with no model")


def audit_proposal_carrier_not_read_flagged():
    # A start call that carries proposal_id is no proposal, even when its result names the id. The transcript holds the real
    # proposal (no model), then a later start that carries proposal_id and names sonnet, whose result names the id too. The
    # reader skips that later start and reads the proposal, so the start is flagged for its missing model. Read as the
    # proposal, the later start would name sonnet and the start would pass.
    folder = audit_folder("proposal-j-carrier")
    carrier_text = "Running task %s as %s." % (AUDIT_PROPOSAL_ID, AUDIT_SESSION_ID)
    path = proposal_calls_setup(folder, [
        (AUDIT_PROPOSAL_USE, proposal_input(None, "x"), AUDIT_PROPOSAL_TEXT),
        ("toolu_carrier_abcd", {"proposal_id": AUDIT_PROPOSAL_ID, "model": "claude-sonnet-5-5"}, carrier_text)])
    if proposal_pairing(path) != (True, None):
        return False, "the scope: the task id does not pair with the proposal, which names no model"
    stdout, reason = proposal_start(folder, path)
    return proposal_judged(stdout, reason, True, ("names no model",) + AUDIT_STOP_LINE)


def proposal_later_calls(count):
    """`count` later start_session calls, each with no proposal_id and a result that names no task id: the calls that follow
    a proposal in the caller's transcript and that the reader counts."""
    return [("toolu_later_%03d" % n, {"initiation": "user_asked", "prompt": "x"}, "session started") for n in range(count)]


def audit_proposal_read_bound_silent():
    # The reader counts start_session calls back from the start and stops at START_CALLS_READ. A proposal with more later start
    # calls than that bound is unread, so the start that carries only proposal_id is silent, though the proposal names no
    # model. The twin has a few fewer later calls, so the proposal is read and its start is flagged for that missing model.
    import start_check
    bound = start_check.START_CALLS_READ
    if bound < 4:
        return False, "the scope: START_CALLS_READ is %d, too small for a twin with fewer later calls" % bound
    first = (AUDIT_PROPOSAL_USE, proposal_input(None, "x"), AUDIT_PROPOSAL_TEXT)
    folder = audit_folder("proposal-k-bound-twin")
    path = proposal_calls_setup(folder, [first] + proposal_later_calls(bound - 3))
    if proposal_pairing(path) != (True, None):
        return False, "the scope: the task id does not pair with the proposal, which names no model"
    stdout, reason = proposal_start(folder, path)
    ok, note = proposal_judged(stdout, reason, True, ("names no model",) + AUDIT_STOP_LINE)
    if not ok:
        return False, "the twin, with fewer later start calls than START_CALLS_READ: " + note
    folder = audit_folder("proposal-k-bound")
    path = proposal_calls_setup(folder, [first] + proposal_later_calls(bound + 1))
    if proposal_pairing(path) != (True, None):
        return False, "the scope: the task id does not pair with the proposal, which names no model"
    stdout, reason = proposal_start(folder, path)
    ok, note = proposal_judged(stdout, reason, False)
    if not ok:
        return False, "the proposal with more later start calls than START_CALLS_READ: " + note
    return True, ("a proposal with more later start calls than START_CALLS_READ is unread, so its start is silent; the same "
                  "proposal with fewer later calls is read, and its start is flagged")


def audit_proposal_unread_prompt_flagged():
    # With no proposal in the transcript, the start's own keys judge it, and a prompt counts among them: a start that carries a
    # prompt and no model names no model. The silent twin is the same start with no prompt, and it runs first.
    folder = audit_folder("proposal-g-prompt")
    path = proposal_calls_setup(folder, [])
    if proposal_pairing(path, AUDIT_PROPOSAL_ID)[0]:
        return False, "the scope: the transcript holds a proposal for task_abcd1234"
    stdout, reason = proposal_start(folder, path, start={"proposal_id": AUDIT_PROPOSAL_ID})
    ok, note = proposal_judged(stdout, reason, False)
    if not ok:
        return False, "the twin, with no prompt and no model: " + note
    stdout, reason = proposal_start(folder, path, start={"proposal_id": AUDIT_PROPOSAL_ID, "prompt": "x"})
    ok, note = proposal_judged(stdout, reason, True, ("names no model", AUDIT_PROPOSAL_ID + ",") + AUDIT_STOP_LINE)
    if not ok:
        return False, "the start with a prompt and no model: " + note
    return True, ("with no proposal in the transcript, a start with a prompt and no model is flagged, and a start with neither "
                  "is silent")


for _label, _check in (
        ("the one PostToolUse command is wired, once, for the desktop start and the start-lane start", audit_wired_once),
        ("a haiku start is silent on a read handoff, and flagged with the stop line on an unread one", audit_haiku_silent),
        ("the full haiku model id is silent on a read handoff, and flagged on an unread one",
         audit_full_haiku_id_silent),
        ("a sonnet start is silent, and a start-lane sonnet start is flagged on an unread handoff only", audit_sonnet_silent),
        ("a start that names no model is flagged on a read and an unread handoff, for the desktop start and the start-lane "
         "start, whatever its prompt opens with", audit_no_model_flagged),
        ("a start with an unread handoff is flagged, with the stop line", audit_unread_handoff_flagged),
        ("a flag with no handoff file is silent", audit_flag_without_handoff_silent),
        ("a handoff with no flag is silent", audit_handoff_without_flag_silent),
        ("no model name is flagged: an unread handoff flags each one, a read handoff flags none", audit_flags_no_model),
        ("control: guard.floor_hit still names a haiku start, which the audit does not use", floor_hit_flags_haiku_start),
        ("the flag names the new session's id from a text response", audit_names_id_text),
        ("the flag names the id from a content-list response", audit_names_id_content_list),
        ("the flag names the id from a content dict response", audit_names_id_content_dict),
        ("the flag names the id from a result dict response", audit_names_id_result_dict),
        ("a start with no readable id still flags, saying the id is unread", audit_no_id_says_unread),
        ("fail open: bad JSON on stdin is silent, exit 0", audit_bad_json_silent_exit0),
        ("fail open: a JSON list on stdin is silent, exit 0", audit_json_list_silent_exit0),
        ("fail open: a number tool_response is silent, exit 0, on an unread handoff", audit_number_response_silent),
        ("fail open: a handoff read that cannot import is silent, exit 0", audit_import_failure_silent_exit0),
        ("an errored start (is_error) on an unread handoff prints nothing", audit_is_error_silent),
        ("an errored start (isError) on an unread handoff prints nothing", audit_isError_silent),
        ("a denied start, and a start-lane refusal, on an unread handoff print nothing", audit_refused_silent),
        ("the flag does not name a JSON field as the session, and says the id is unread",
         audit_field_text_no_id_unread),
        ("the flag does not name the word session_start as the session, and says the id is unread",
         audit_word_session_start_no_id_unread),
        ("the flag names the real id after a field name, not the field", audit_field_text_names_real_id),
        ("control: a real id in plain text is still named", audit_plain_text_real_id_control),
        ("a start whose result holds a local_<uuid> id names that id in the flag", audit_names_local_id_text),
        ("control: a start whose result holds a session_ id names it, and is not reported as unread",
         audit_session_id_still_read_control),
        ("a lane start with no tags, read from its prompt, with no model is flagged, with the stop line",
         audit_lane_no_model_flagged),
        ("control: a lane start with no tags, read from its prompt, naming sonnet passes", audit_lane_sonnet_silent),
        ("one rule: a lane start with no tags, read from its prompt, naming fable with no owner grant is flagged, with the stop line", audit_lane_fable_flagged),
        ("a lane start with no tags, read from its prompt, naming opus with no owner grant is flagged, with the stop line",
         audit_lane_opus_flagged),
        ("a live timed override that take() lifts is not flagged on an Opus lane start",
         audit_opus_lane_timed_override_silent),
        ("control: with no override, the Opus lane start is flagged", audit_opus_lane_no_override_flags),
        ("a live scoped timed grant for agent-model-cap that take() lifts is not flagged on an Opus lane start",
         audit_opus_lane_scoped_timed_silent),
        ("control: a live scoped timed grant for another rule lifts no Opus lane start, and the start is flagged",
         audit_opus_lane_other_rule_flags),
        ("stop_line_first: a long reason list leads with the stop line, keeps the first reasons and says showing K of N",
         audit_stop_line_first),
        ("proposal start: silent when its proposal names a model, flagged for the same pairing with no model",
         audit_proposal_modeled_silent),
        ("proposal start: flagged as naming no model when its proposal names none", audit_proposal_unmodeled_flagged),
        ("proposal start: silent when its proposal is unread, with no transcript_path or no proposal in the transcript",
         audit_proposal_unread_silent),
        ("proposal start: flagged for Opus when its proposal is a lane start with no owner grant",
         audit_proposal_opus_lane_flagged),
        ("proposal start: pairs by task id, so a reworded result is silent when it names a model",
         audit_proposal_reworded_silent),
        ("proposal start: a task id matches as a whole word, so task_ab's start is flagged for its own missing model",
         audit_proposal_prefix_id_flagged),
        ("proposal start: with only task_abcd in the transcript, task_ab's start is silent (unread), task_abcd's is flagged",
         audit_proposal_prefix_id_unread_silent),
        ("proposal start: with no proposal in the transcript, a lane start that names Opus with no owner grant is flagged",
         audit_proposal_unread_opus_flagged),
        ("proposal start: with no proposal in the transcript, a blank model is flagged, and no model key is silent",
         audit_proposal_unread_model_key),
        ("proposal start: a newline before the task id still pairs it, so the start is flagged for naming no model, and silent "
         "for sonnet", audit_proposal_newline_before_id),
        ("proposal start: a tab before the task id still pairs it, so the start is flagged for naming no model",
         audit_proposal_tab_before_id),
        ("proposal start: a start that names a model is judged on it over a proposal that names none, so it is silent",
         audit_proposal_own_model_silent),
        ("proposal start: a start call that carries proposal_id is no proposal, so the earlier proposal is read and flagged",
         audit_proposal_carrier_not_read_flagged),
        ("proposal start: more later start calls than START_CALLS_READ leave the proposal unread, so its start is silent",
         audit_proposal_read_bound_silent),
        ("proposal start: with no proposal in the transcript, a start with a prompt and no model is flagged",
         audit_proposal_unread_prompt_flagged)):
    LOG_CHECKS_EXTRA.append(("start-session: " + _label, _check))
    FIXTURELESS_CHECKS.add(_check)
