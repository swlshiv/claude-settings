"""The one reader of a cap lift's deadline, `_agentCapUntil` (decision `agent-model-cap`).

Two callers read the field: `config_watch` (its sweep judges the deadline and reverts an expired
lift) and `guard_model_cap` (`lift_past_deadline`, read before a spawn). Both ask this module where
the field sits and what instant it names, so a change to the field's name or place is one edit.

Stdlib only, and it imports no guard module, so a spawn that reads it pays two stdlib imports
(`json`, `datetime`) the guard already holds. `config_watch` imports the whole guard when it loads;
this module is why the spawn check does not.
"""

import json
from datetime import datetime, timezone

EXPIRY_FIELD = "_agentCapUntil"
# The field's old name, read too until OLD_NAME_ENDS, so a deadline written before the rename still
# counts. Delete both lines and the old name's reader on that day.
OLD_EXPIRY_FIELD = "_subagentCapUntil"
OLD_NAME_ENDS = "2026-11-09"


def expiry_of(parsed):
    """Return (where, value) for the deadline field of one parsed settings document.

    `where` is "top" when the field sits where it belongs, "env" when it sits inside the `env`
    block instead (a mistake, not an absence), or None when the field is nowhere in the document.
    A document that is not a JSON object reads as (None, None).
    """
    if not isinstance(parsed, dict):
        return (None, None)
    env = parsed.get("env")
    for field in (EXPIRY_FIELD, OLD_EXPIRY_FIELD):
        value = parsed.get(field)
        if isinstance(value, str):
            return ("top", value)
        value = env.get(field) if isinstance(env, dict) else None
        if isinstance(value, str):
            return ("env", value)
    return (None, None)


def expiry_location(content):
    """Return `expiry_of` for a file's bytes. Bytes that are not a JSON object give (None, None)."""
    if content is None:
        return (None, None)
    try:
        parsed = json.loads(content.decode("utf-8", "replace"))
    except Exception:
        return (None, None)
    return expiry_of(parsed)


def instant_of(raw):
    """Return the timezone-aware instant an ISO-8601 text names (a bare time reads as UTC, a trailing
    Z as UTC), or None when the text does not parse."""
    try:
        text = raw.strip()
        if text[-1:] in ("Z", "z"):
            text = text[:-1] + "+00:00"
        instant = datetime.fromisoformat(text)
    except Exception:
        return None
    return instant if instant.tzinfo is not None else instant.replace(tzinfo=timezone.utc)
