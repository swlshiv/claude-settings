# section 43880
# Ruling 58b (owner, 20:56 CST Dec 2, 2026): "approving this for now with follow ups/re-check as a debt". The PreToolUse
# guard hook's kill goes to the app's 600 s. The one home of that number is hooks/limits.json, row `command-hook-timeout`,
# and settings.json's PreToolUse guard.py hook carries the same value. This case pins the two together. The row is read
# through hooks/limits.py limit(), never copied. The timeout is read from the PreToolUse command that runs hooks/guard.py.
# The SubagentStop guard.py entry has its own timeout and is not judged here.
#
# SCOPE FIRST. The case counts the PreToolUse guard hooks before it reads the row, so a settings.json with no guard entry
# fails on that named cause. A missing row is an assert that names the row, never a KeyError. The case reads the real files
# and no clock and no fixture, so it joins FIXTURELESS_CHECKS and a family run builds no fixture.
FAMILY = "hook-timeout"

TIMEOUT_ROW = "command-hook-timeout"
TIMEOUT_GUARD_SCRIPT = '/hooks/guard.py"'  # the guard's script as a hook command names it, its closing quote included


def timeout_guard_hooks():
    """The timeout of each command hook under settings.json's PreToolUse entries that runs hooks/guard.py, in file order.
    A hook that sets no timeout gives None."""
    with open(os.path.join(REPO, "settings.json"), encoding="utf-8") as handle:
        entries = json.load(handle)["hooks"].get("PreToolUse", [])
    return [hook.get("timeout") for entry in entries for hook in entry.get("hooks", [])
            if hook.get("type") == "command" and TIMEOUT_GUARD_SCRIPT in hook.get("command", "")]


def timeout_row_case():
    """The PreToolUse guard.py hook's timeout equals the command-hook-timeout row. One such hook must be found first."""
    import limits  # the one reader of hooks/limits.json (hooks/limits.py)
    timeouts = timeout_guard_hooks()
    if len(timeouts) != 1:
        return False, "the scope: %d PreToolUse command hooks run hooks/guard.py, not one (ruling 58b)" % len(timeouts)
    try:
        want = limits.limit(TIMEOUT_ROW)
    except (KeyError, limits.LimitsError):
        return False, "hooks/limits.json has no %s row (ruling 58b)" % TIMEOUT_ROW
    if timeouts[0] != want:
        return False, ("the PreToolUse guard.py hook's timeout is %r in settings.json, not the %s row's %r (ruling 58b)"
                       % (timeouts[0], TIMEOUT_ROW, want))
    return True, "the PreToolUse guard.py hook's timeout is %r, the %s row" % (want, TIMEOUT_ROW)


# LOG_CHECKS_EXTRA joined LOG_CHECKS in section 40805, so this check joins LOG_CHECKS directly, with its family set here.
TIMEOUT_ROW_LABEL = "hook-timeout: the PreToolUse guard.py hook's timeout is the command-hook-timeout row (ruling 58b)"
LOG_FAMILY[TIMEOUT_ROW_LABEL] = FAMILY
LOG_CHECKS = LOG_CHECKS + ((TIMEOUT_ROW_LABEL, timeout_row_case),)
FIXTURELESS_CHECKS.add(timeout_row_case)
