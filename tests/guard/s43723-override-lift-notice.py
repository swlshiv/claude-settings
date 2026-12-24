# section 43723
FAMILY = "override"
#
# When an owner override lifts a refusal, the guard prints one line on stdout: a PreToolUse JSON object whose
# hookSpecificOutput.additionalContext names the lifted rule and says override, with no permissionDecision, so the
# normal permission flow runs. Claude does not see stderr from a hook that
# exits 0, and it does see additionalContext, so the line goes on stdout. ov_names_lift in section 36421 reads it.
#
# Cases 1 and 2 need that line, so they fail until the guard prints it. Case 3 needs no output at all. Case 4 is a
# control: a never-lifted act stays refused, and no lift line names its rule. Each case makes its calls through
# ovl_call, which runs the same guard call as ov_call (section 36421) and keeps the guard run's stdout and stderr.
OVL_KILL_RULE = "machine-wide-kill"  # the rule that refuses `kill $(pgrep ...)` (section 36421, ov_log_check)
OVL_NEVER_RULE = "frozen-path"  # the rule that refuses a Write of the override file, which no override lifts


def ovl_call(tool, tool_input, cwd, config, session, seconds, **who):
    """One guard call through ov_call. Returns (decision, reason, stdout, stderr lines), where stdout is the guard run's
    stdout, stripped, and the stderr lines are its non-empty lines. A spy on subprocess.run keeps the run whose command
    is the launch command guard_start() gives (the launcher, which runs the guard), so the one decide() call is read once.
    `who` is ov_call's agent_id, agent_type, load and env."""
    runs = []
    real_run = subprocess.run
    launch = guard_start()

    def spy(command, *args, **kwargs):
        result = real_run(command, *args, **kwargs)
        # decide() runs every call under the load-brake probe with the neutral reading (s27664), so the guard run is the
        # probe's command, not the launch command: both count as the one guard run.
        probe = isinstance(command, (list, tuple)) and len(command) > 2 and list(command[1:3]) == ["-c", LB_PROBE]
        if isinstance(command, (list, tuple)) and (list(command) == launch or probe):
            runs.append(result)
        return result

    with mock.patch.object(subprocess, "run", spy):
        got, reason = ov_call(tool, tool_input, cwd, config, session, seconds, **who)
    if len(runs) != 1:
        return "no-run", "the guard ran %d times for one call" % len(runs), "", []
    stderr = [line for line in runs[0].stderr.splitlines() if line.strip()]
    return got, reason, runs[0].stdout.strip(), stderr


def ovl_lift_check(prompt, name):
    """Type `prompt`, then make one call that a kill refusal would stop. The act is allowed, and stdout holds the one
    JSON line that names the rule and says override."""
    config, session = ov_config(name), "ovl-" + name
    note = ov_type(config, session, prompt)
    if note:
        return False, note
    got, reason, stdout, _stderr = ovl_call("Bash", {"command": OV_KILL}, NOGIT, config, session, 60)
    problem = ov_want(got, reason, "allow", OVL_KILL_RULE)
    if problem:
        return False, "the lifted act: %s" % problem
    if not stdout:
        return False, "the lifted act printed nothing on stdout, want one JSON line that names %r and says override" % (
            OVL_KILL_RULE)
    if not ov_names_lift(stdout, OVL_KILL_RULE):
        return False, "the stdout line does not name %r and say override, or it has a permissionDecision: %r" % (
            OVL_KILL_RULE, stdout[:160])
    return True, "stdout holds one context line that names %r: %s" % (OVL_KILL_RULE, stdout[:100])


def ovl_timed_check():
    """A timed override (`override 15m`) lifts a kill refusal and prints one stdout line that names the rule."""
    return ovl_lift_check("override 15m", "notice-timed")


def ovl_once_check():
    """A one-act override (`override`) lifts a kill refusal and prints one stdout line that names the rule."""
    return ovl_lift_check("override", "notice-once")


def ovl_quiet_check():
    """A call that no rule refuses prints no output, on stdout or stderr, while an override is live, a timed one or a
    one-act one. A line on every call would turn this red."""
    for prompt, name in (("override 15m", "quiet-timed"), ("override", "quiet-once")):
        config, session = ov_config(name), "ovl-" + name
        note = ov_type(config, session, prompt)
        if note:
            return False, note
        got, reason, stdout, stderr = ovl_call("Bash", {"command": "echo ovl-quiet"}, NOGIT, config, session, 60)
        problem = ov_want(got, reason, "allow", "")
        if problem:
            return False, "under `%s`, a call no rule refuses: %s" % (prompt, problem)
        if stdout or stderr:
            return False, "under `%s`, a call no rule refuses printed output: stdout %r, stderr %r" % (
                prompt, stdout[:120], stderr[:2])
    return True, "an allowed call under a timed and a one-act override prints no output"


def ovl_never_lifted_check():
    """A Write of the override file stays refused under a live timed override, and no lift line names its rule."""
    config, session = ov_config("never-lifted"), "ovl-never-lifted"
    note = ov_type(config, session, "override 15m")
    if note:
        return False, note
    tool_input = {"file_path": slash(ov_pass_path(config, session)), "content": "{}"}
    got, reason, stdout, stderr = ovl_call("Write", tool_input, NOGIT, config, session, 60)
    problem = ov_want(got, reason, "deny", OVL_NEVER_RULE)
    if problem:
        return False, "the never-lifted act: %s" % problem
    if ov_names_lift(stdout, OVL_NEVER_RULE) or any(OVL_NEVER_RULE in line for line in stderr):
        return False, "the refused act printed a lift line that names %r: stdout %r, stderr %r" % (
            OVL_NEVER_RULE, stdout[:120], stderr[:2])
    return True, "the write of the override file stays refused under %s, and no lift line names it" % OVL_NEVER_RULE


def ovl_service_check():
    """An in service grant lifts a kill refusal, and stdout holds one line whose context reads `in service: <rule>`
    with no permissionDecision. The owner's typed line names the rule, so the line names the same rule."""
    config, session = ov_config("notice-service"), "ovl-notice-service"
    note, _ = ov_svc_type(config, session, "in service " + OVL_KILL_RULE)
    if note:
        return False, note
    got, reason, stdout, _stderr = ovl_call("Bash", {"command": OV_KILL}, NOGIT, config, session, 60)
    problem = ov_want(got, reason, "allow", OVL_KILL_RULE)
    if problem:
        return False, "the lifted act: %s" % problem
    if len(stdout.splitlines()) != 1 or not lift_line.names_service(stdout, OVL_KILL_RULE):
        return False, "the stdout is not one line that reads `in service: %s` with no permissionDecision: %r" % (
            OVL_KILL_RULE, stdout[:160])
    return True, "stdout holds one context line that reads `in service: %s`: %s" % (OVL_KILL_RULE, stdout[:100])


# A lifted load brake skips only the load brake (decisions machine-load-brake, owner-override): the later rules still
# judge the call. A call that no override lifts is refused by its own rule, never by the brake. Each case reads a Full
# machine. OVL_LIFT is the owner's typed grant.
OVL_LIFT = "override load-brake 1h"
OVL_FULL = lb_reading(memory_pct=97.2)
OVL_AGENT_WHO = {"agent_id": OV_AGENT, "agent_type": "general-purpose"}
OVL_BUILDER_WHO = {"agent_id": OV_AGENT, "agent_type": "builder"}


def ovl_later_rule_check(name, rule, call_of, who, typed=OVL_LIFT):
    """The call of `call_of(config)`, (tool, tool_input, cwd), is refused by `rule` at a Full reading with `typed` live.
    Scope: at a normal reading with no grant, `rule` refuses the same call, so it is the later rule that is judged."""
    def check():
        config, session = ov_config(name), "ovl-" + name
        tool, tool_input, cwd = call_of(config)
        got, reason, _stdout, _stderr = ovl_call(tool, tool_input, cwd, config, session, 0, load=LB_NORMAL, **who)
        problem = ov_want(got, reason, "deny", rule)
        if problem:
            return False, "scope, at a normal reading: %s" % problem
        note = ov_type(config, session, typed) if typed else ""
        if note:
            return False, note
        got, reason, _stdout, _stderr = ovl_call(tool, tool_input, cwd, config, session, 60, load=OVL_FULL, **who)
        if got != "deny":
            return False, "at a Full reading the call is %s, want a %s refusal: %s" % (got, rule, reason[:120])
        if reason.startswith("load-brake: "):
            return False, "the load brake refused it, want %s: %s" % (rule, reason[:120])
        problem = ov_want(got, reason, "deny", rule)
        return (not problem), problem or "refused by %s" % rule
    return check


def ovl_frozen_shell(config):
    return "Bash", {"command": "echo x > " + slash(os.path.join(config, "settings.json"))}, NOGIT


def ovl_frozen_write(config):
    return "Write", {"file_path": slash(os.path.join(config, "settings.json")), "content": "{}"}, NOGIT


def ovl_builder_heredoc(_config):
    repo = os.path.join(ROOT, "grant", "ovl-builder")
    if not os.path.isdir(repo):
        gs_repo("ovl-builder", [("src/app.py", "x = 1\n")])
    return "Bash", {"command": "cat > src/test_app.py <<'EOF'\nx = 1\nEOF"}, repo


def ovl_lifted_echo_check():
    """Control: under the grant at a Full reading, an agent's `echo hi` passes, and stdout holds one lift line that names
    load-brake."""
    config, session = ov_config("brake-echo"), "ovl-brake-echo"
    note = ov_type(config, session, OVL_LIFT)
    if note:
        return False, note
    got, reason, stdout, _stderr = ovl_call("Bash", {"command": "echo hi"}, NOGIT, config, session, 60,
                                            load=OVL_FULL, **OVL_AGENT_WHO)
    problem = ov_want(got, reason, "allow", "load-brake")
    if problem:
        return False, problem
    if len(stdout.splitlines()) != 1 or not ov_names_lift(stdout, "load-brake"):
        return False, "stdout is not one lift line that names load-brake: %r" % stdout[:160]
    return True, "allow, with one lift line that names load-brake"


def ovl_blanket_heavy_check():
    """Control: a one-act blanket `override`, which reaches the main session only, passes its heavy command. On a darwin
    host the queue-required rule refuses this command as load-brake, so there stdout holds the one lift line."""
    config, session = ov_config("brake-blanket"), "ovl-brake-blanket"
    note = ov_type(config, session, "override")
    if note:
        return False, note
    got, reason, stdout, _stderr = ovl_call("Bash", {"command": "pytest -q"}, NOGIT, config, session, 60, load=OVL_FULL,
                                             env={"CI": None, "GITHUB_ACTIONS": None})   # either one turns the queue off
    problem = ov_want(got, reason, "allow", "load-brake")
    if problem:
        return False, problem
    if sys.platform == "darwin" and not (len(stdout.splitlines()) == 1 and ov_names_lift(stdout, "load-brake")):
        return False, "stdout is not one lift line that names load-brake: %r" % stdout[:160]
    return True, "allow"


def ovl_brake_offer_check():
    """Control: with no grant and no vetoed act, a Full reading refuses by load-brake, and the offer line is last."""
    config, session = ov_config("brake-offer"), "ovl-brake-offer"
    got, reason, _stdout, _stderr = ovl_call("Bash", {"command": "echo hi"}, NOGIT, config, session, 0,
                                             load=OVL_FULL, **OVL_AGENT_WHO)
    problem = ov_want(got, reason, "deny", "load-brake")
    if problem:
        return False, problem
    if not reason.startswith("load-brake: ") or not reason.rstrip().endswith(
            _lb_override.offer("load-brake", agent_id=OV_AGENT).strip()):
        return False, "not a load-brake refusal that ends with its offer line: %s" % reason[-160:]
    return True, "load-brake refusal that ends with its offer line"


def ovl_two_brakes_check():
    """A lane session's `pytest -q` at a Full reading meets two load-brake refusals in one call: the lane's own brake, then
    the queue-required rule. A one-act blanket `override` passes it, and the lift line names load-brake once. Scope: with
    no grant the lane's brake refuses it at Full, and on a darwin host the queue rule refuses it at a normal reading."""
    config, session = ov_config("brake-two"), "ovl-brake-two"
    transcript = os.path.join(config, "lane.jsonl")
    write(transcript, "".join(line + "\n" for line in LB_LANE))
    env = dict(ROLE_ENV, CI=None, GITHUB_ACTIONS=None)

    def call(seconds, reading):
        return ovl_call("Bash", {"command": "pytest -q"}, NOGIT, config, session, seconds, load=reading, env=env,
                        transcript=transcript)

    got, reason, _stdout, _stderr = call(0, OVL_FULL)
    problem = ov_want(got, reason, "deny", "load-brake")
    if problem or "end your turn" not in reason:
        return False, "scope: the lane's own brake does not refuse at Full: %s" % (problem or reason[:120])
    if sys.platform == "darwin":
        got, reason, _stdout, _stderr = call(10, LB_NORMAL)
        problem = ov_want(got, reason, "deny", "load-brake")
        if problem or "compile-queue" not in reason:
            return False, "scope: the queue rule does not refuse at a normal reading: %s" % (problem or reason[:120])
    note = ov_type(config, session, "override", seconds=20)
    if note:
        return False, note
    got, reason, stdout, _stderr = call(60, OVL_FULL)
    problem = ov_want(got, reason, "allow", "load-brake")
    if problem:
        return False, problem
    if len(stdout.splitlines()) != 1 or stdout.count("load-brake") != 1:
        return False, "stdout is not one lift line that names load-brake once: %r" % stdout[:160]
    return True, "allow, with one lift line that names load-brake once"


def ovl_veto_crash_check():
    """A guard copy whose never_lifted raises. Under a live `override load-brake` at a Full reading, an agent's echo stays
    refused by load-brake: a veto that cannot be read keeps the brake. Scope: the intact guard passes the same call."""
    folder = ca_copy("veto-crash", drop_layout=False)
    guard_file = os.path.join(folder, "hooks", "guard.py")
    with open(guard_file, encoding="utf-8") as handle:
        source = handle.read()
    head = "def never_lifted(payload, tool: str, tool_input: dict, cwd: str, own_frozen: bool = False) -> bool:\n"
    if source.count(head) != 1:
        return False, "setup: guard.py does not hold one never_lifted definition line"
    crashing = source.replace("\ndef judge(payload)",
                              "\ndef never_lifted(*_args, **_kwargs):\n    raise RuntimeError(\"veto read\")\n\n\ndef judge(payload)")
    if crashing == source:
        return False, "setup: guard.py holds no judge definition to put the crashing veto before"
    write(guard_file, crashing)
    config, session = ov_config("brake-veto-crash"), "ovl-brake-veto-crash"
    note = ov_type(config, session, OVL_LIFT)
    if note:
        return False, note
    case = ov_case("Bash", {"command": "echo hi"}, NOGIT, config, session, 60, load=OVL_FULL, **OVL_AGENT_WHO)
    got, reason = decide(dict(case, guard=guard_file))
    problem = ov_want(got, reason, "deny", "load-brake")
    if problem or not reason.startswith("load-brake: "):
        return False, "with a veto that raises: %s" % (problem or "not a load-brake refusal: %s" % reason[:120])
    got, reason = ov_call("Bash", {"command": "echo hi"}, NOGIT, config, session, 70, load=OVL_FULL, **OVL_AGENT_WHO)
    problem = ov_want(got, reason, "allow", "load-brake")
    if problem:
        return False, "scope, the intact guard under the same grant: %s" % problem
    return True, "a veto that raises keeps the load-brake refusal"


def ovl_audit_lift_check():
    """A background Audit: spawn that the brake refuses, lifted by the owner's `override load-brake`: stdout holds one
    object that names the lift once, and the audit flag reads `sent`. Scope: with no grant the brake refuses the spawn
    and the audit stays owed."""
    folder = ca_copy("intact", drop_layout=False)
    cfg = ca_config("brake-audit", None)
    flag, why = ca_owed(folder, cfg)
    if why:
        return False, why
    spawn = dict(CA_AUDIT, run_in_background=True)
    got, reason = _decision(ca_call(folder, cfg, "Agent", spawn, load=LB_BUSY, seconds=0))
    problem = ov_want(got, reason, "deny", "load-brake")
    if problem:
        return False, "scope, with no grant: %s" % problem
    if ca_sent_why(flag) == "":
        return False, "scope: the refused spawn marked the audit flag sent"
    note = ov_type(cfg, CA_SID, OVL_LIFT, seconds=10)
    if note:
        return False, note
    run = ca_call(folder, cfg, "Agent", spawn, load=LB_BUSY, seconds=60)
    stdout = run.stdout.strip()
    if len(stdout.splitlines()) != 1 or not ov_names_lift(stdout, "load-brake"):
        return False, "stdout is not one lift line that names load-brake: %r" % stdout[:200]
    if stdout.count("override lifted: load-brake") != 1 or stdout.count("load-brake") != 1:
        return False, "the lift notice is not printed exactly once: %r" % stdout[:200]
    why = ca_sent_why(flag)
    if why:
        return False, "after the lifted Audit: spawn, %s" % why
    return True, "one lift line, and the audit flag reads sent"


OVL_CHECKS = (
    ("override notice: brake lift: an agent's frozen-path shell write is refused by frozen-path",
     ovl_later_rule_check("brake-frozen", "frozen-path", ovl_frozen_shell, OVL_AGENT_WHO)),
    ("override notice: brake lift: a builder's heredoc test write is refused by builder-test-edit",
     ovl_later_rule_check("brake-builder", "builder-test-edit", ovl_builder_heredoc, OVL_BUILDER_WHO)),
    ("override notice: brake lift: an agent's pkill is refused by machine-wide-kill",
     ovl_later_rule_check("brake-pkill", OVL_KILL_RULE,
                          lambda config: ("Bash", {"command": "pkill -f override-target"}, NOGIT), OVL_AGENT_WHO)),
    ("override notice: brake lift: an Opus spawn is refused by agent-model-cap",
     ovl_later_rule_check("brake-opus", "agent-model-cap",
                          lambda config: ("Agent", dict(OV_OPUS_SPAWN), NOGIT), {})),
    ("override notice: brake lift: with no grant, a vetoed file write is refused by the vetoed rule, not the brake",
     ovl_later_rule_check("brake-nogrant", "frozen-path", ovl_frozen_write, OVL_AGENT_WHO, typed="")),
    ("override notice: brake lift: control, an agent's echo passes with one lift line", ovl_lifted_echo_check),
    ("override notice: brake lift: control, a one-act blanket override passes a heavy command", ovl_blanket_heavy_check),
    ("override notice: brake lift: control, with no grant and no veto the brake refuses with its offer line",
     ovl_brake_offer_check),
    ("override notice: brake lift: a one-act blanket override passes a call that two load-brake refusals meet",
     ovl_two_brakes_check),
    ("override notice: brake lift: a veto that cannot be read keeps the brake under a live grant", ovl_veto_crash_check),
    ("override notice: brake lift: a lifted Audit: spawn prints the notice once and marks the audit sent",
     ovl_audit_lift_check),
    ("in service notice: a grant lifts a kill, and stdout holds one context line that reads in service: <rule>",
     ovl_service_check),
    ("override notice: a timed override lifts a kill, and stdout names the rule in a context line", ovl_timed_check),
    ("override notice: a one-act override lifts a kill, and stdout names the rule in a context line", ovl_once_check),
    ("override notice: an allowed call under a live override prints no output", ovl_quiet_check),
    ("override notice: a never-lifted act stays refused, and no lift line names its rule", ovl_never_lifted_check),
)
# Late sections join LOG_CHECKS directly: LOG_CHECKS_EXTRA joined in section 40805, and a later append is in no run.
for _label, _check in OVL_CHECKS:
    LOG_FAMILY[_label] = _family(_label)
    FIXTURELESS_CHECKS.add(_check)
LOG_CHECKS = LOG_CHECKS + OVL_CHECKS
