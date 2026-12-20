"""The one reader of the stdout line that a lifted act prints (decision `owner-override`, an owner override lets a refused or asked act through).

A valid override that lifts a refusal prints one PreToolUse JSON object: hookSpecificOutput.additionalContext
names the lifted rule and says override, and there is no permissionDecision, so the normal permission flow runs.
hooks/guard_core.py refuse() prints it. An allow that rewrites a spawn's prompt prints an object with no permissionDecision
either: rewrite_block reads it. The guard tests (tests/guard/) and the hook tests (hooks/test_*.py) import these readers.
Nothing copies them.
"""
import json


def context_block(text):
    """The hookSpecificOutput of `text` when `text` is one PreToolUse JSON object with a string additionalContext and
    no permissionDecision, else None."""
    try:
        parsed = json.loads(text)
    except (TypeError, ValueError):
        return None
    block = parsed.get("hookSpecificOutput") if isinstance(parsed, dict) else None
    if not isinstance(block, dict) or block.get("hookEventName") != "PreToolUse":
        return None
    if "permissionDecision" in block or not isinstance(block.get("additionalContext"), str):
        return None
    return block


def rewrite_block(text):
    """The hookSpecificOutput of `text` when `text` is one PreToolUse JSON object that rewrites a spawn's input: a dict
    updatedInput and no permissionDecision, with or without context lines (hooks/guard_core.py CALL_REWRITE, printed by
    hooks/guard_handoff.py on an allow and by hooks/guard_core.py refuse() on a lift). The harness reads that object as an
    allow, so a reader of a guard run takes it as an allow.
    None when `text` is no such object."""
    try:
        parsed = json.loads(text)
    except (TypeError, ValueError):
        return None
    block = parsed.get("hookSpecificOutput") if isinstance(parsed, dict) else None
    if not isinstance(block, dict) or block.get("hookEventName") != "PreToolUse":
        return None
    if "permissionDecision" in block or not isinstance(block.get("updatedInput"), dict):
        return None
    return block


def names_lift(text, rule):
    """True when `text` is the one line a lifted act prints, and its additionalContext names `rule` and says override.
    `rule` is one rule name or a tuple of them."""
    block = context_block(text)
    if block is None:
        return False
    context = block["additionalContext"]
    names = (rule,) if isinstance(rule, str) else tuple(rule or ())
    return "override" in context and any(name and name in context for name in names)


def names_service(text, name):
    """True when `text` is the one line an in service lift prints (decision `in-service`), and its additionalContext
    reads `in service: <name>`. `name` is the rule or the hook file the owner typed after `in service`. It is not a
    line that says override, so names_lift never reads it."""
    block = context_block(text)
    return block is not None and bool(name) and ("in service: " + name) in block["additionalContext"]


def note_of(text):
    """The additionalContext of the one line a guard prints when it allows a call and leaves a note for the session (decision
    rerun-after-body-edit-guard). It has the lift line's shape with no override in it, so decide() reads it as "unparsable"
    too. None when `text` is no such line."""
    block = context_block(text)
    return block["additionalContext"] if block else None


def lift_of(got, reason, rule):
    """True when a guard verdict is a lift of `rule`. decide() in tests/guard reads a line with no permissionDecision
    as "unparsable", so only that verdict with the one line that names `rule` counts as a lift: an owner override's
    line, or an in service line for the same rule."""
    return got == "unparsable" and (names_lift(reason, rule) or names_service(reason, rule))
