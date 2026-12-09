# section 43880
# Ruling 58b (owner, 20:56 CST Dec 2, 2026): "approving this for now with follow ups/re-check as a debt". The PreToolUse
# guard hook's kill goes to the app's 600 s. The one home of that number is hooks/limits.json, row `command-hook-timeout`,
# and settings.json's PreToolUse guard.py hook carries the same value. This case pins the two together. The row is read
# through hooks/limits.py limit(), never copied. The timeout is read from the PreToolUse command that runs hooks/guard.py.
# The SubagentStop guard.py entry has its own timeout and is not judged here.
#
# The stale-install hook (hooks/stale_install.py) has no row in the model table, so the judge scope does not reach it. It
# has its own check, stale_install_timeout_case, below: its timeout takes the command-hook-timeout row, and that value
# exceeds the hook's budget: the stale-install-run-seconds row (300 s), up to 9 local git reads of 10 s each (decision
# stale-install-cost, a pin with no origin ref), and TERM_GRACE (5 s): 395 s in all, read from the module and the limits file.
#
# Ruling 86e (owner, 01:38 CST Dec 4, 2026, "86e approved and we follow up later"): every judge hook goes to the app's 600 s.
# The judge scope is every settings.json command hook whose (script, event) has a row in the model table, read through
# lint/hook_catalog.py model_table, so the allow list is that constant and never a copy. The local_time hook on
# UserPromptSubmit is one of those judge hooks, but it is pinned to its own row, local-time-hook-timeout, and to no other.
# Its timeout is the owner's typed-prompt choice (Q122, settled for now at 600 s by the page save of 20:12 CST Dec 7, 2026),
# so the owner may set it apart from the shared row without this case refusing a row-valid value.
#
# SCOPE FIRST. The case counts the PreToolUse guard hooks before it reads the row, so a settings.json with no guard entry
# fails on that named cause. It also counts the judge hooks, so an empty model-table scope fails on its own named cause.
# It finds the local_time entry the same way, so a settings.json with no such entry fails on its own named cause too.
# A missing row is an assert that names the row, never a KeyError. The case reads the real files and no clock and no
# fixture, so it joins FIXTURELESS_CHECKS and a family run builds no fixture.
FAMILY = "hook-timeout"

TIMEOUT_ROW = "command-hook-timeout"
TIMEOUT_GUARD_SCRIPT = '/hooks/guard.py"'  # the guard's script as a hook command names it, its closing quote included

# The typed-prompt hook of local_time: its settings.json entry (script, event), and its own row.
LOCAL_TIME_HOOK = ("hooks/local_time.py", "UserPromptSubmit")
LOCAL_TIME_ROW = "local-time-hook-timeout"


def timeout_guard_hooks():
    """The timeout of each command hook under settings.json's PreToolUse entries that runs hooks/guard.py, in file order.
    A hook that sets no timeout gives None."""
    with open(os.path.join(REPO, "settings.json"), encoding="utf-8") as handle:
        entries = json.load(handle)["hooks"].get("PreToolUse", [])
    return [hook.get("timeout") for entry in entries for hook in entry.get("hooks", [])
            if hook.get("type") == "command" and TIMEOUT_GUARD_SCRIPT in hook.get("command", "")]


def judge_hooks():
    """(script, event, timeout) of each settings.json command hook whose (script, event) has a row in the model table,
    in file order. A hook that sets no timeout gives None. The table is hook_catalog.model_table, the one reader of
    decisions/agent-model-cap.md's rows; no list of hooks is kept here."""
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
                    if key in table:
                        found.append((script, event, hook.get("timeout")))
    return found


def local_time_timeouts():
    """(script, event, timeout) of each settings.json command hook that runs LOCAL_TIME_HOOK's script under its event, in
    file order. A hook that sets no timeout gives None."""
    with open(os.path.join(REPO, "settings.json"), encoding="utf-8") as handle:
        hooks = json.load(handle)["hooks"]
    script, event = LOCAL_TIME_HOOK
    found = []
    for entry in hooks.get(event, []):
        for hook in entry.get("hooks", []):
            if hook.get("type") == "command" and script in (hook.get("command") or ""):
                found.append((script, event, hook.get("timeout")))
    return found


def timeout_row_case():
    """The PreToolUse guard.py hook's timeout, and each judge hook's timeout other than local_time's, equal the
    command-hook-timeout row. The guard is one hook (ruling 58b); the judge hooks are every command hook the model table
    names (ruling 86e). The local_time hook on UserPromptSubmit is one of the judge hooks, but its timeout is pinned to its
    own row, local-time-hook-timeout, and to no other."""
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
    shared = [(script, event, timeout) for script, event, timeout in judges if (script, event) != LOCAL_TIME_HOOK]
    for script, event, timeout in shared:
        if timeout != want:
            return False, ("the %s %s hook's timeout is %r in settings.json, not the %s row's %r (ruling 86e)"
                           % (script, event, timeout, TIMEOUT_ROW, want))
    found = local_time_timeouts()
    if len(found) != 1:
        return False, "the scope: %d settings.json UserPromptSubmit hooks run hooks/local_time.py, not one" % len(found)
    try:
        own_want = limits.limit(LOCAL_TIME_ROW)
    except (KeyError, limits.LimitsError):
        return False, "hooks/limits.json has no %s row for the local_time hook" % LOCAL_TIME_ROW
    script, event, timeout = found[0]
    if timeout != own_want:
        return False, ("the %s %s hook's timeout is %r in settings.json, not the %s row's %r (its own row)"
                       % (script, event, timeout, LOCAL_TIME_ROW, own_want))
    return True, ("the PreToolUse guard.py hook and the %d other judge hooks take the %s row, %r s, and the local_time hook "
                  "takes its own row, %r s" % (len(shared), TIMEOUT_ROW, want, own_want))


# LOG_CHECKS_EXTRA joined LOG_CHECKS in section 40805, so this check joins LOG_CHECKS directly, with its family set here.
TIMEOUT_ROW_LABEL = ("hook-timeout: the guard hook and each judge hook but local_time take the command-hook-timeout row "
                     "(rulings 58b, 86e)")
LOG_FAMILY[TIMEOUT_ROW_LABEL] = FAMILY
LOG_CHECKS = LOG_CHECKS + ((TIMEOUT_ROW_LABEL, timeout_row_case),)
FIXTURELESS_CHECKS.add(timeout_row_case)


# The stale-install hook's budget, the cost its timeout must cover: the installer bound (row stale-install-run-seconds), then
# up to STALE_GIT_READS local git reads of GIT_TIMEOUT each, then TERM_GRACE. The bound comes from the limits file and the
# two times from the module's assignments. The read count is no module constant: it is the count decision stale-install-cost
# gives for one turn, which is 8 on a trigger prompt and 9 with a pin that has no origin ref.
STALE_INSTALL_HOOK = os.path.join(REPO, "hooks", "stale_install.py")
STALE_INSTALL_ROW = "stale-install-run-seconds"
STALE_GIT_READS = 9  # decision stale-install-cost: 8 reads on a trigger prompt, plus 1 for a pin with no origin ref


def stale_install_constant(path, name):
    """The literal a module assigns to `name` at its top level, read from its source with ast, so the module is not imported.
    None when it assigns no such name."""
    import ast
    with open(path, encoding="utf-8") as handle:
        tree = ast.parse(handle.read())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in node.targets):
            return ast.literal_eval(node.value)
    return None


def stale_install_timeouts():
    """(event, timeout) of each settings.json command hook that runs hooks/stale_install.py, in file order. A hook with no
    timeout gives None."""
    with open(os.path.join(REPO, "settings.json"), encoding="utf-8") as handle:
        hooks = json.load(handle)["hooks"]
    found = []
    for event, entries in hooks.items():
        for entry in entries:
            for hook in entry.get("hooks", []):
                if hook.get("type") == "command" and "stale_install.py" in (hook.get("command") or ""):
                    found.append((event, hook.get("timeout")))
    return found


def stale_install_timeout_case():
    """The one settings.json hook that runs hooks/stale_install.py takes the command-hook-timeout row, and that value exceeds
    the hook's budget (stale_install_constant reads the module, the limits file reads the rows). A missing row or constant
    names itself; it never raises."""
    import limits  # the one reader of hooks/limits.json (hooks/limits.py)
    found = stale_install_timeouts()
    if len(found) != 1:
        return False, "the scope: %d settings.json command hooks run hooks/stale_install.py, not one" % len(found)
    event, timeout = found[0]
    try:
        want = limits.limit(TIMEOUT_ROW)
    except (KeyError, limits.LimitsError):
        return False, "hooks/limits.json has no %s row" % TIMEOUT_ROW
    if timeout != want:
        return False, ("the stale_install hook (%s) has timeout %r in settings.json, not the %s row's %r"
                       % (event, timeout, TIMEOUT_ROW, want))
    try:
        bound = limits.limit(STALE_INSTALL_ROW)
    except (KeyError, limits.LimitsError):
        return False, "hooks/limits.json has no %s row, so the stale_install budget has no installer bound" % STALE_INSTALL_ROW
    git_timeout = stale_install_constant(STALE_INSTALL_HOOK, "GIT_TIMEOUT")
    grace = stale_install_constant(STALE_INSTALL_HOOK, "TERM_GRACE")
    if git_timeout is None or grace is None:
        return False, "the scope: hooks/stale_install.py assigns no GIT_TIMEOUT or no TERM_GRACE constant"
    budget = bound + STALE_GIT_READS * git_timeout + grace
    if not timeout > budget:
        return False, ("the stale_install hook's timeout %r s does not exceed its budget %r s: the %s row's %r s, %d git reads "
                       "of %r s each, and TERM_GRACE %r s" % (timeout, budget, STALE_INSTALL_ROW, bound, STALE_GIT_READS,
                                                              git_timeout, grace))
    return True, ("the stale_install hook takes the %s row, %r s, above its %r s budget" % (TIMEOUT_ROW, want, budget))


STALE_TIMEOUT_LABEL = ("hook-timeout: the stale_install hook takes the command-hook-timeout row, above its installer bound, "
                       "git reads and TERM_GRACE")
LOG_FAMILY[STALE_TIMEOUT_LABEL] = FAMILY
LOG_CHECKS = LOG_CHECKS + ((STALE_TIMEOUT_LABEL, stale_install_timeout_case),)
FIXTURELESS_CHECKS.add(stale_install_timeout_case)
