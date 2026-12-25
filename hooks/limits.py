#!/usr/bin/env python3
"""The fixed limits: numbers an outsider imposes on our runs, or that the owner picked.

hooks/limits.json is the one home. Each row names its imposer, its source, the date the
source was read and its source_kind, the kind of evidence the source holds. Read a number through limit(id);
never copy it into code. Standard library only.
"""
import json
import os
import re
import time

HERE = os.path.dirname(os.path.realpath(__file__))
COMMAND_HOOK_ROW = "command-hook-timeout"  # the app's own limit for a command hook: the one home of this id, read by each judge hook
MIN_USEFUL_SWEEP_ROW = "session-end-min-useful-sweep"  # the least sweep worth starting at SessionEnd, and the tail a deadline pass keeps: the one home of this id, read by janitor/session_end_sweep.py and janitor/sweep.py
NAMES_OWNER = re.compile(r"\bowner\b", re.IGNORECASE)  # matches the word "owner" alone, so every wording of the owner needs owner_picked
# Phrases that name a lane, a session or a self-pick as the one who picked the number. They match picker wording only,
# never the bare words, because an outside source may say "session transcripts" and a note may say "this lane".
NAMES_SELF_PICK = re.compile(
    r"\bself[- ]?pick(?:s|ed)?\b|\bour own (pick|choice)\b|\bown pick\b|\bmy (?:pick|choice)\b"
    r"|\bI (?:picked|chose|selected|decided)\b|\bpicked here\b"
    r"|\b(?:lane|session)(?:'s|s')? (?:own )?pick\b"
    r"|\b(?:picked|chosen|chose|selected|decided) by (?:this |the |a |our )?(?:lane|session)\b"
    r"|\b(?:this |the |our )?(?:lane|session) (?:picked|chose|selected|decided)\b",
    re.IGNORECASE)
REQUIRED = ("id", "value", "unit", "imposer", "source", "date", "source_kind")
# Each source_kind names the evidence its source must hold, as (pattern, what it finds). The self-pick wording check
# cannot see a neutral wording such as "chosen to keep runs short". The evidence refuses only a row that has none; a row
# that holds the evidence passes, whatever its wording.
CLOCK_TIME = re.compile(r"\b\d{1,2}:\d{2}\b")
OUTSIDE_URL = re.compile(r"https?://\S+")
# At least 3 words, and no space inside either quote mark. The edge rule refuses the lone quote in 5"x then a "passage".
QUOTED_PASSAGE = re.compile(r'"[^"\s]+(?:\s+[^"\s]+){2,}"|\u201c[^\u201d\s]+(?:\s+[^\u201d\s]+){2,}\u201d')
APP_VERSION = re.compile(r"\b\d+\.\d+\.\d+\b")
SAMPLE_COUNT = re.compile(r"\bn = \d+\b")
ISO_DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
KIND_EVIDENCE = {
    "owner-ruling": ((CLOCK_TIME, "a clock time such as 12:59"),),
    "outside-doc": (
        (OUTSIDE_URL, "an http or https URL"),
        (QUOTED_PASSAGE, "a quoted passage of at least 3 words in double quotes, with no space inside either quote mark"),
    ),
    "outside-code": ((APP_VERSION, "a dotted app version such as 2.1.334"),),
    "outside-measured": ((SAMPLE_COUNT, "a sample count written n = N"), (ISO_DATE, "a date written YYYY-MM-DD")),
}
# The win32 CPU rows hold a busy share of CPU time, so each is refused at add time unless it is in (0, 1] with this unit
# (hooks/guard_load_brake.py reads them as that share).
WIN_BUSY_SHARE_ROWS = ("load-per-cpu-win32", "load-per-cpu-full-win32")
WIN_BUSY_SHARE_UNIT = "busy share, 0 to 1"
ID_FORM = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
DATE_FORM = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class LimitsError(ValueError):
    """The limits file holds a row that cannot stand as a fixed limit."""


def limits_path():
    return os.path.join(HERE, "limits.json")


def _text(row, field, where):
    value = row.get(field)
    if not isinstance(value, str) or not value.strip():
        raise LimitsError("%s: missing or empty field '%s'" % (where, field))
    return value


def _check_kind(row, where):
    """The row's source_kind is a known kind, and its source holds that kind's evidence."""
    kind = row["source_kind"]
    if kind not in KIND_EVIDENCE:
        raise LimitsError("%s: source_kind %r is not one of %s" % (where, kind, ", ".join(sorted(KIND_EVIDENCE))))
    if kind == "owner-ruling" and row.get("owner_picked") is not True:
        raise LimitsError("%s: source_kind 'owner-ruling' needs field 'owner_picked' to be true" % where)
    for pattern, wanted in KIND_EVIDENCE[kind]:
        if not pattern.search(row["source"]):
            raise LimitsError("%s: source_kind %r needs %s in field 'source'" % (where, kind, wanted))


def _check_row(row, index):
    if not isinstance(row, dict):
        raise LimitsError("row #%d: not an object" % index)
    where = "row '%s'" % row["id"] if isinstance(row.get("id"), str) and row["id"] else "row #%d" % index
    for field in REQUIRED:
        if field not in row:
            raise LimitsError("%s: missing field '%s'" % (where, field))
    for field in ("id", "unit", "imposer", "source", "date", "source_kind"):
        _text(row, field, where)
    if not ID_FORM.match(row["id"]):
        raise LimitsError("%s: field 'id' is not kebab-case" % where)
    value = row["value"]
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise LimitsError("%s: field 'value' is not a number: %r" % (where, value))
    if not DATE_FORM.match(row["date"]):
        raise LimitsError("%s: field 'date' is not YYYY-MM-DD: %r" % (where, row["date"]))
    picked = row.get("owner_picked")
    if picked is not None and not isinstance(picked, bool):
        raise LimitsError("%s: field 'owner_picked' is not true or false" % where)
    if NAMES_OWNER.search(row["imposer"]) and picked is not True:
        raise LimitsError("%s: imposer is the owner, so field 'owner_picked' must be true" % where)
    _check_kind(row, where)
    for flag in ("enforced", "verified"):
        if flag in row and not isinstance(row[flag], bool):
            raise LimitsError("%s: field '%s' is not true or false" % (where, flag))
    for field in ("source", "imposer"):
        if NAMES_SELF_PICK.search(row[field]):
            raise LimitsError("%s: field '%s' names a lane, a session or a self-pick as the picker, so no outsider or "
                              "owner stands behind the number" % (where, field))
    if row["id"] in WIN_BUSY_SHARE_ROWS and (not 0 < value <= 1 or row["unit"] != WIN_BUSY_SHARE_UNIT):
        raise LimitsError("%s: the win32 CPU reading is a %s, so the value must be above 0 and at most 1 and field 'unit' "
                          "must be exactly %r" % (where, WIN_BUSY_SHARE_UNIT, WIN_BUSY_SHARE_UNIT))
    platform = row.get("platform")
    if platform is not None and (not isinstance(platform, str) or not platform):
        raise LimitsError("%s: field 'platform' is not a platform name" % where)
    names = row.get("fields")
    if names is not None and (not isinstance(names, list) or not all(isinstance(n, str) and n for n in names)):
        raise LimitsError("%s: field 'fields' is not a list of field names" % where)


def rows(path=None):
    """The validated rows, read from the data file on each call.

    A missing or unreadable file raises, and so does a malformed one. A silent default would
    hide a lost source.
    """
    path = path or limits_path()
    with open(path, encoding="utf-8") as handle:
        try:
            data = json.load(handle)
        except ValueError as error:
            raise LimitsError("%s is not valid JSON: %s" % (path, error))
    listed = data.get("rows") if isinstance(data, dict) else None
    if not isinstance(listed, list):
        raise LimitsError("%s: no 'rows' list" % path)
    seen = set()
    for index, row in enumerate(listed):
        _check_row(row, index)
        if row["id"] in seen:
            raise LimitsError("row '%s': id appears more than once" % row["id"])
        seen.add(row["id"])
    return listed


def limit(limit_id, path=None):
    """The value of row `limit_id`. An unknown id raises KeyError."""
    for row in rows(path):
        if row["id"] == limit_id:
            return row["value"]
    raise KeyError(limit_id)


def platform_limit(base, platform, path=None):
    """The value of the row for `base` on `platform` (a sys.platform name such as "darwin"), or None when no row has that
    platform. A row is one when its id is `base-<platform>` and its field 'platform' names it. A platform with no row has
    no limit, so its caller judges nothing."""
    for row in rows(path):
        if row.get("platform") == platform and row["id"] == "%s-%s" % (base, platform):
            return row["value"]
    return None


def field_cap(field, path=None):
    """The cap in characters for a hook output field, or None when no row caps it.

    A row caps a field only when its `fields` list names it and both `enforced` and `verified` are true.
    The smallest such row wins. A row with no `fields` caps nothing, so an unverified or unenforced row stays a reference.
    """
    caps = [row["value"] for row in rows(path)
            if row.get("enforced") is True and row.get("verified") is True and field in row.get("fields", ())]
    return min(caps) if caps else None


def hook_budget(reserve_id, base_id=COMMAND_HOOK_ROW):
    """Seconds a hook may use: the row `base_id` (the command-hook-timeout row unless the caller names the row of its own
    event) less the row `reserve_id`, which holds what the hook still needs after its last read. None when either row cannot
    be read (a missing id, a malformed row or file) or the result is not above 0, so a caller that cannot read its budget
    refuses (decision guard-hooks-fail-closed)."""
    try:
        budget = float(limit(base_id)) - float(limit(reserve_id))
    except Exception:
        return None
    return budget if budget > 0 else None


def seconds_left(budget, started, now=None):
    """Seconds left of `budget` (hook_budget's answer) at `now`, a time.monotonic reading, for a hook that started at `started`.
    A budget that cannot be read leaves nothing. `now` is a clock function: the caller's own `time.monotonic`, so a test that
    replaces its clock sees the call; None reads the time module's."""
    if budget is None:
        return 0.0
    return budget - ((now or time.monotonic)() - started)


def judge_seconds_left(started, now=None):
    """The time a model-judge call may wait: seconds left of the command-hook-timeout row less one full hang stop
    (git_reads.ready_start_needs), the room kept for the work after the call, counted from `started`, the hook's own
    time.monotonic reading at the start of its main(). Never below 0. A row or reserve that cannot be worked out leaves 0,
    so a fail-closed judge ends in its own refusal, not the app's silent cut."""
    try:
        import git_reads  # lazy: only a judge call needs the reserve
        reserve = git_reads.ready_start_needs()
        budget = float(limit(COMMAND_HOOK_ROW)) - reserve
    except Exception:  # an unreadable row, or a bin/verdict that will not load
        return 0.0
    if reserve <= 0:  # no bin/verdict, or the stop is off: there is no room to work out
        return 0.0
    return max(0.0, seconds_left(budget, started, now))
