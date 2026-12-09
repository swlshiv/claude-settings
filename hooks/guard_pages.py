"""The guard's pages family: the pages rules, with the question-form module they load.

This module holds the question-form loader the page rules call, and the crash refusal that loader prints.
The family's rules move here from guard.py in a later move (decision guard-split-by-family: a rule lives in
its family's module).
"""
import json
import sys

from guard_core import HOOKS_HOME as _HERE, cap_safe, record

# INSTALL_ID = "uninstalled"


def _family_crash_refuse():
    # A second copy of guard.py's `_print_crash_refuse`, on purpose: a family module must not import the
    # printer from guard.py (guard.py imports this module, and a guard module that fails to load must not
    # take the printer with it), and guard.py's copy must not depend on any guard module, because its load
    # failure prints it. Keep the text of both the same (decision guard-hooks-fail-closed).
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse", "permissionDecision": "deny",
        "permissionDecisionReason": (
            "guard-crash: the guard is missing a part and cannot judge this call, so it refuses every call, "
            "Bash and PowerShell too. Remedy: in your own terminal, not a Claude session, run "
            "install.sh from the claude-settings checkout (Windows: install.ps1), then retry. "
            "No override lifts this refusal, because the failed guard cannot check the acts that "
            "no override lifts. (decision guard-hooks-fail-closed, a guard with a missing part "
            "refuses the call)")}}))


def _question_form_module():
    """hooks/question_form.py, told this file's folder, so a stamped copy in guard.d/<id>/ finds the install's
    lint/ and skills/. The one home of the import. A copy whose question_form will not import, or lacks
    use_hooks_home, refuses the call as guard-crash (decision install-hooks-whole): the SystemExit passes the
    `except Exception` of each page check, so none of them allows on it."""
    try:
        import question_form
        question_form.use_hooks_home(_HERE)
    except Exception as exc:
        record("", "deny", "guard-crash", cap_safe("question_form: " + type(exc).__name__ + ": " + str(exc), 200))
        _family_crash_refuse()
        sys.exit(0)
    return question_form
