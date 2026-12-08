# section 43880
# Ruling 58b (owner, 20:56 CST Dec 2, 2026): "approving this for now with follow ups/re-check as a debt". The PreToolUse
# guard hook's kill goes to the app's 600 s. The one home of that number is hooks/limits.json, row `command-hook-timeout`,
# and settings.json's PreToolUse guard.py hook carries the same value. This case pins the two together. The row is read
# through hooks/limits.py limit(), never copied. The timeout is read from the PreToolUse command that runs hooks/guard.py.
# The SubagentStop guard.py entry has its own timeout and is not judged here.
#
# Ruling 86e (owner, 01:38 CST Dec 4, 2026, "86e approved and we follow up later"): every judge hook goes to the app's 600 s.
# The judge scope is every settings.json command hook whose (script, event) has a row in the model table, read through
# lint/hook_catalog.py model_table, so the allow list is that constant and never a copy. One hook is left out by name,
# JUDGE_EXCLUDED: local_time on UserPromptSubmit keeps its own value, the row `local-time-hook-timeout`, while question Q122
# (60 or 600 s) is open.
#
# SCOPE FIRST. The case counts the PreToolUse guard hooks before it reads the row, so a settings.json with no guard entry
# fails on that named cause. It also counts the judge hooks, so an empty model-table scope fails on its own named cause.
# A missing row is an assert that names the row, never a KeyError. The case reads the real files and no clock and no
# fixture, so it joins FIXTURELESS_CHECKS and a family run builds no fixture.
FAMILY = "hook-timeout"

TIMEOUT_ROW = "command-hook-timeout"
TIMEOUT_GUARD_SCRIPT = '/hooks/guard.py"'  # the guard's script as a hook command names it, its closing quote included

# The judge hooks the scope leaves out, by (script, event), each with its reason. Its timeout is not read here.
JUDGE_EXCLUDED = {
    ("hooks/local_time.py", "UserPromptSubmit"): "the app's own default for this event is 30 s, and question Q122 (60 or "
                                                 "600 s) is still open: a typed prompt would be held for 600 s",
}
EXCLUDED_ROW = "local-time-hook-timeout"  # the excluded hook's value; the owner approved 60 s at 13:56 CST Dec 7, Q122 asks 60 or 600 s


def timeout_guard_hooks():
    """The timeout of each command hook under settings.json's PreToolUse entries that runs hooks/guard.py, in file order.
    A hook that sets no timeout gives None."""
    with open(os.path.join(REPO, "settings.json"), encoding="utf-8") as handle:
        entries = json.load(handle)["hooks"].get("PreToolUse", [])
    return [hook.get("timeout") for entry in entries for hook in entry.get("hooks", [])
            if hook.get("type") == "command" and TIMEOUT_GUARD_SCRIPT in hook.get("command", "")]


def judge_hooks():
    """(script, event, timeout) of each settings.json command hook whose (script, event) has a row in the model table,
    in file order, minus JUDGE_EXCLUDED. A hook that sets no timeout gives None. The table is hook_catalog.model_table,
    the one reader of decisions/agent-model-cap.md's rows; no list of hooks is kept here."""
    import sys
    lint = os.path.join(REPO, "lint")
    if lint not in sys.path:
        sys.path.insert(0, lint)
    import hook_catalog
    with open(os.path.join(REPO, "settings.json"), encoding="utf-8") as handle:
        hooks = json.load(handle)["hooks"]
    table = hook_catalog.model_table(list(hooks))
    found = []
    for event, entries in hooks.items():
        for entry in entries:
            for hook in entry.get("hooks", []):
                if hook.get("type") != "command":
                    continue
                for script in hook_catalog.CMD_PATH.findall(hook.get("command") or ""):
                    key = (script, event)
                    if key in table and key not in JUDGE_EXCLUDED:
                        found.append((script, event, hook.get("timeout")))
    return found


def excluded_timeouts():
    """(script, event, timeout) of each JUDGE_EXCLUDED hook as settings.json holds it now, in JUDGE_EXCLUDED's order."""
    with open(os.path.join(REPO, "settings.json"), encoding="utf-8") as handle:
        hooks = json.load(handle)["hooks"]
    found = []
    for script, event in JUDGE_EXCLUDED:
        for entry in hooks.get(event, []):
            for hook in entry.get("hooks", []):
                if hook.get("type") == "command" and script in (hook.get("command") or ""):
                    found.append((script, event, hook.get("timeout")))
    return found


def timeout_row_case():
    """The PreToolUse guard.py hook's timeout, and each judge hook's timeout, equal the command-hook-timeout row. The guard
    is one hook (ruling 58b); the judge hooks are every command hook the model table names (ruling 86e). The excluded
    hook takes its own row, local-time-hook-timeout."""
    import limits  # the one reader of hooks/limits.json (hooks/limits.py)
    timeouts = timeout_guard_hooks()
    if len(timeouts) != 1:
        return False, "the scope: %d PreToolUse command hooks run hooks/guard.py, not one (ruling 58b)" % len(timeouts)
    judges = judge_hooks()
    if not judges:
        return False, "the scope: no settings.json command hook has a row in the model table (ruling 86e)"
    try:
        want = limits.limit(TIMEOUT_ROW)
    except (KeyError, limits.LimitsError):
        return False, "hooks/limits.json has no %s row (ruling 58b)" % TIMEOUT_ROW
    if timeouts[0] != want:
        return False, ("the PreToolUse guard.py hook's timeout is %r in settings.json, not the %s row's %r (ruling 58b)"
                       % (timeouts[0], TIMEOUT_ROW, want))
    for script, event, timeout in judges:
        if timeout != want:
            return False, ("the %s %s hook's timeout is %r in settings.json, not the %s row's %r (ruling 86e)"
                           % (script, event, timeout, TIMEOUT_ROW, want))
    try:
        excluded_want = limits.limit(EXCLUDED_ROW)
    except (KeyError, limits.LimitsError):
        return False, "hooks/limits.json has no %s row for the excluded local_time hook (Q122 is open)" % EXCLUDED_ROW
    for script, event, timeout in excluded_timeouts():
        if timeout != excluded_want:
            return False, ("the %s %s hook's timeout is %r in settings.json, not the %s row's %r s (the owner approved 60 s at "
                           "13:56 CST Dec 7; Q122 asks 60 or 600 s and is still open)"
                           % (script, event, timeout, EXCLUDED_ROW, excluded_want))
    return True, ("the PreToolUse guard.py hook and the %d judge hooks take the %s row, %r s"
                  % (len(judges), TIMEOUT_ROW, want))


# LOG_CHECKS_EXTRA joined LOG_CHECKS in section 40805, so this check joins LOG_CHECKS directly, with its family set here.
TIMEOUT_ROW_LABEL = "hook-timeout: the guard hook and each judge hook take the command-hook-timeout row (rulings 58b, 86e)"
LOG_FAMILY[TIMEOUT_ROW_LABEL] = FAMILY
LOG_CHECKS = LOG_CHECKS + ((TIMEOUT_ROW_LABEL, timeout_row_case),)
FIXTURELESS_CHECKS.add(timeout_row_case)
