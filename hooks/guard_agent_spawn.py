"""The guard's agent-spawn family: the model each Agent, Task or Workflow spawn may run on.

guard.py is the only entry point, and it calls these checks in its fixed order. The family holds the brief marker
scanner, the step-up check (rule roles-third-round-steps-up), the readers of the role rows and round rows in the model
record, the fill of a call's model and effort, the role model check (rules agent-role-model and agent-role-model-unread), the Opus ceiling and the cap lift
past its deadline (rule agent-model-cap), and the spawn reader the checks share.
Other files reach these names through `guard`. This module's own `Rule index:` section lists each rule added
here; guard.py's header lists the earlier ones.

Rule index:

  fix-verifier-clean-merge  deny. A reviewer spawn whose brief's first non-blank line starts with `Fix check`, when only
                       clean merges of origin's default branch sit between a reviewed commit the brief names and the
                       live head. No fix verifier is owed there. A brief line `Owed because: <reason>` allows, and so
                       does a git read that fails. An override lifts it. (pr-review-record)
"""
# INSTALL_ID = "uninstalled"

import os
import re

import git_reads
import guard_core
from guard_core import REFUTER_ROLE, layout_module as _layout_module
from guard_model_cap import lift_past_deadline
from guard_pointer import pointer_checkout
from guard_rule9 import SCRIPT_BOUND, SPAWN_TOOLS, floor_hit, script_agent_calls, script_loop_hits, script_loop_roles


# The one marker scanner reads shared_names.BRIEF_MARKERS; each row is compiled once, at import.
from shared_names import BRIEF_MARKERS, opens_fence  # noqa: E402  the one homes of the marker rows and the fence line
_MARKER_ROWS = tuple((kind, re.compile(text), position) for kind, text, position in BRIEF_MARKERS)


def brief_first_line(brief) -> str:
    """A brief's first non-blank line, or "" for a brief that is not text. The one home of the first-line pick."""
    if not isinstance(brief, str):
        return ""
    return next((line for line in brief.split("\n") if line.strip()), "")


def _fenced_spans(brief: str) -> list:
    """The (start, end) offsets between each pair of ``` fence lines (shared_names.opens_fence). An odd number of
    fence lines gives no span: which line is the stray one is unknown, and a fence must never hide a real marker."""
    fences, offset = [], 0
    for line in brief.split("\n"):
        if opens_fence(line.strip()):
            fences.append(offset)
        offset += len(line) + 1
    return [] if len(fences) % 2 else list(zip(fences[::2], fences[1::2]))


def marker_scan(brief) -> list:
    """The [(kind, n)] markers of a brief, read from BRIEF_MARKERS, in the order a reader meets them: each "line-start"
    match in line order, then each "first-line" row's hit in table order. A "line-start" row reads every line of the
    brief outside a closed ``` fence (_fenced_spans); a "first-line" row reads the first non-blank line alone. n is the row's group 1, or None for a row with none
    (the audit marker). A brief that is not text has none. Pure: no I/O, no process, no file. The two positions read
    different spans of the brief (decision agent-model-cap); BRIEF_MARKERS says which row uses which."""
    if not isinstance(brief, str):
        return []
    first = brief_first_line(brief)
    fenced = _fenced_spans(brief)
    starts, leads = [], []
    for kind, rx, position in _MARKER_ROWS:
        if position == "line-start":
            found = list(rx.finditer(brief))
            starts.extend((hit.start(), kind, hit.group(1) if rx.groups else None) for hit in found
                          if not any(start < hit.start() < end for start, end in fenced))
        else:
            hit = rx.search(first)
            found = [hit] if hit else []
            leads.extend((kind, hit.group(1) if rx.groups else None) for hit in found)
    return [(kind, n) for _, kind, n in sorted(starts)] + leads


def marker_hits(brief) -> set:
    """The {(kind, n)} markers of a brief: the one marker scanner (marker_scan) as a set."""
    return set(marker_scan(brief))


def brief_markers(brief) -> list:
    """The [(kind, n)] round and try markers of a brief in line order, with the first-line one last: marker_scan
    without the audit marker, which has no n. Line order picks which refusal text a reviewer brief gets."""
    return [(kind, n) for kind, n in marker_scan(brief) if n is not None]


# A Workflow agent() call is read statically; one whose prompt or model the scan cannot read passes.
def step_up_hit(tool: str, tool_input) -> str:
    """The step-up reason for a spawn whose marker and model disagree, or "". Only a line
    that starts with the marker, or the brief's first line, counts. An Agent or Task call with no model comes here filled (spawn_fill); a call
    left with none is refused on a later-round or fix-verifier brief, and on a first-round brief is left to the role model check (role_model_one). A reviewer on either that names Opus
    passes here and is refused by the Opus ceiling (opus_spawn_hit), so the reason names Sonnet only (decision agent-model-cap)."""
    if tool in SPAWN_TOOLS and isinstance(tool_input.get("prompt"), str):
        return step_up_reason(tool_input["prompt"], tool_input.get("subagent_type"), tool_input.get("model"),
                              agent_call=True)
    if tool == WORKFLOW_TOOL and isinstance(tool_input.get("script"), str):
        for prompt, bodies in script_agent_calls(tool_input["script"]):
            keys, unseen = {}, set()
            for k, u, _ in bodies:
                keys.update(k)
                unseen |= u
            if prompt is None or "model" in unseen or "..." in unseen:
                continue
            role = None if "agentType" in unseen else keys.get("agentType")
            reason = step_up_reason(prompt, role, keys.get("model"))
            if reason:
                return reason
    return ""


def hook_fill_model(pointer, table, subagent_type, prompt) -> str:
    """The model spawn_fill puts on an Agent or Task call of `subagent_type` that names none, or "" when it puts none
    there: no subagent_type, no readable record, no row, or Opus with no standing grant. The floor is not read here,
    since a step-up refusal asks this and the floor holds the step-up."""
    if table is None or not str(subagent_type or "").strip():
        return ""
    model = spawn_row(pointer, role_name(table, subagent_type), prompt)[0]
    if not model or opus_without_grant({"model": model, "subagent_type": subagent_type, "prompt": prompt}):
        return ""
    return model


def step_up_remedy(agent_call, role, prompt, want) -> str:
    """The sentence after a step-up reason. An Agent or Task call (`agent_call`) names no model: the sentence says to drop
    the field when the spawn hook fills `want` from a readable record, and else that the hook does not fill it. A Workflow
    agent() call is never filled, so it names the model."""
    if not agent_call:
        return " Spawn it with model %s." % want
    pointer = pointer_checkout()
    if hook_fill_model(pointer, role_model_table(pointer), role, prompt) == want:
        return " Drop the model field: the spawn hook fills it."
    return " The spawn hook does not fill that model for this call."


def step_up_reason(prompt: str, role, model, rounds=None, agent_call=False) -> str:
    """The step-up refusal for a brief whose marker and model disagree, or "". The model each marker needs is its round row
    (role_round_model; `rounds` is role_round_table's read, read here when not given). The second round must name its row's model exactly.
    A later round or a fix verifier must not name a model below its row; above it passes here, and the Opus ceiling judges Opus."""
    model = str(model or "").strip().lower()
    spelled, role = role, role_key(role)
    if rounds is None:
        rounds = role_round_table(pointer_checkout())
    named = role_model_rank(model) if model else None
    for kind, n in brief_markers(prompt):
        if role == "reviewer" and kind.lower() == "round" and int(n) > int(ROLE_REVIEWER_FREE_ROUNDS[-1]):
            return ("There is no reviewer round %s (decision hold-unsafe-after-round-3): after a failed round 3, a fresh judge "
                    "and a fresh refuter run the net-value test." % n)
        if role == "reviewer" and kind.lower() == "round" and n != "1":
            want = role_round_model(rounds, role, n)
            if want and (named is None or named < ROLE_MODEL_RANK.index(want)
                         or (n in ROLE_ROUND_EXACT and named > ROLE_MODEL_RANK.index(want))):
                return ("Reviewer round %s runs on %s." % (n, want.capitalize())
                        + step_up_remedy(agent_call, spelled, prompt, want))
    if role == "reviewer" and ("fixcheck", None) in marker_hits(prompt):
        want = role_round_model(rounds, role, ROLE_ROUND_FIX)
        if want and (not model or (named is not None and named < ROLE_MODEL_RANK.index(want))):
            return ("Reviewer fix verifier runs on %s." % want.capitalize()
                    + step_up_remedy(agent_call, spelled, prompt, want))
    if role == "reviewer" and not fix_verifier_or_later_round(prompt):
        want = role_round_model(rounds, role, "1")
        # A blank model runs the reviewer's role row, which the role model check judges (agent-role-model), so only a named model can be below.
        if want and named is not None and named < ROLE_MODEL_RANK.index(want):
            return "Reviewer round 1 runs on %s." % want.capitalize() + step_up_remedy(agent_call, spelled, prompt, want)
    return ""


def fix_verifier_or_later_round(prompt) -> bool:
    """True when the brief is a fix verifier's or names a round after the first, so it is not a first-round brief: any other reviewer brief is the first round's."""
    return ("fixcheck", None) in marker_hits(prompt) or any(
        kind.lower() == "round" and n != "1" for kind, n in brief_markers(prompt))


# THE ROLE MODEL ROW (rule agent-role-model, decision agent-model-cap). The model per role is read at each spawn from the
# pointer checkout's decision record, so the guard holds no copy of the table. A row names a role in its first cell and a
# model in its second; a first cell that holds anything but role words (a qualifier such as `reviewer, rounds 2 and 3`, a
# skill, a hook) names no role, and the first row for a role wins. Cost per Agent or Task spawn: a few reads of the record
# (spawn_fill and role_model_check each read it for the table and the call's row) and, for a spawn the fill leaves with no
# model, one read of the agent files. No process starts and no file is written, except the one `agent-role-model-unread`
# log line when a read fails.
from shared_names import MODEL_FAMILIES  # noqa: E402  the one home of the model list, shared with lint/report_guard.py
ROLE_MODEL_RANK = MODEL_FAMILIES  # the family a model name holds ranks by its place here; fable ranks above opus
ROLE_TABLE_FILE = "agent-model-cap.md"   # inside the record folder that lint/layout.py names
ROLE_TABLE_MAX = 256 * 1024
ROLE_WORD = re.compile(r"[A-Za-z][A-Za-z-]*$")
ROLE_FIRST_WORD = re.compile(r"\W*([A-Za-z]+)")
ROLE_PARENTHETICAL = re.compile(r"\([^)]*\)")
ROLE_DEFAULT = "general-purpose"
EFFORT_LEVELS = ("low", "medium", "high", "xhigh", "max")  # the words an effort cell or an `effort:` key can hold
# The cells that say a row sets no effort (`model default: the call passes no effort`, `none set: ...`, `session default: ...`, `n/a`).
# An effort cell that starts with neither a level nor one of these is a typo, and lint/check_agent_models.py (judge_row_problems) says so.
NO_EFFORT_CELL = re.compile(r"\W*(?:model default|session default|none set|default|n/a)\b", re.IGNORECASE)
# A reviewer brief whose round has a round row above the reviewer's row (a `Round N of 3` marker, a
# fix verifier brief) may run on that row's model: role_round_table reads the rows, and ROLE_ROUND_FALLBACK stands in for any row the
# record does not hold. A reviewer whose brief's first non-blank line starts with FIX_CHECK_MARKER (a fix verifier) runs its fix verifier row.
# Today every reviewer round row is Sonnet, so none sits above the reviewer's row and no marker lifts a reviewer.
# An Explore may run Sonnet, above its Haiku row, only when its brief's first non-blank line carries
# EXPLORE_AUDIT_MARKER (decision agent-model-cap). An Explore on Opus is refused with or without it (opus_spawn_hit) and lifted by his held model or `override`.
# Case-sensitive, so lowercase prose does not count. It counts on the first line, with anything ahead of it, as BRIEF_MARKERS says; marker_hits reads it.
from shared_names import EXPLORE_AUDIT_MARKER, FIX_CHECK_MARKER  # noqa: E402  the one home, shared with the spawn judge (hooks/call_judge.py)
EXPLORE_ROLE = "Explore"
ROLE_REVIEWER_FREE_ROUNDS = ("2", "3")  # the rounds of ROLE_ROUND_FALLBACK's reviewer rows, one home for the default
ROLE_MODEL_ENV = "CLAUDE_CODE_SUBAGENT_MODEL"
ROLE_WORKFLOW_MODEL_ENV = "CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL"  # the model a no-model Workflow agent() call is served
ROLE_MODEL_REASON = (
    "Rule (configuration): this spawn names a model above the one its role runs on. Remedy: %s%s. "
    "(decision agent-model-cap)"
)
ROLE_ABOVE_FILLED_REMEDY = "drop the model field"
# A call the hook does not fill (a Workflow agent(), a call with no subagent_type) names the row's model: dropping the
# field can draw the no-model refusal.
ROLE_ABOVE_UNFILLED_REMEDY = "set the model field to {model}"
# A reviewer has a second way past its row, so only its refusal names it. Rounds come from the constant at call time.
ROLE_REVIEWER_ROUND_REMEDY = ", or, when this brief is for review round %s, open its first line with a `Round N of 3` marker (%s)"
ROLE_REVIEWER_FIX_VERIFIER_REMEDY = (", or, when this brief is a fix verifier, open its first line with the `%s` marker, "  # glossary-ok: names the literal round form below
                                  "or with `Round N of 3 (fix check)` (N = %s)")
# Last sentence of a reviewer's refusal. It says the role model applies only while no round row sits above the reviewer row.
ROLE_REVIEWER_FIRST_ROUND_NOTE = "; review round 1 and the test-author run on their role's model"
ROLE_TEST_AUTHOR_NOTE = "; the test-author runs on its role's model"
# An Explore has a second way past its row, so only its refusal names it, and only for a ranked model: the marker
# does not lift a model the table does not rank.
ROLE_EXPLORE_AUDIT_REMEDY = ", or, when this brief is an audit, open its first line with the `%s` marker"
ROLE_NO_MODEL_MATCH = "no model, role "   # the matched text of the no-model refusal, which never_lifted reads
ROLE_BELOW_REASON = (
    "Rule (configuration): this spawn names a model below the one its role runs on (%s). Remedy: %s. "
    "(decision agent-model-cap)"
)
ROLE_BELOW_FILLED_REMEDY = "drop the model field, and the spawn hook fills it"
ROLE_BELOW_UNFILLED_REMEDY = "name the role's model: set the model field to {model}"  # a call the hook does not fill
ROLE_NO_MODEL_REASON = (
    "Rule (configuration): this spawn names no model, its role has no model of its own, and no default "
    "model is set, so it would run on its parent's model. Remedy: name the role's model%s, or name an "
    "agent type that has a row in the role table, whose model the spawn hook fills. "
    "(decision agent-model-cap)"
)
# A Workflow agent() call that names a role with a row and no model: the agent file's pin does not reach it, so it runs
# the Workflow default model. It is refused when that default is unset or not the row's model. Its remedy names no model
# for a Haiku row, as the reason above.
ROLE_WORKFLOW_NO_MODEL_REASON = (
    "Rule (configuration): this Workflow agent() call names a role that has a row in the role table, but no `model`, "
    "and the Workflow default model is unset or is not that row's model, so it would not run on its role's model. "
    "Remedy: add `model` to the call's options, and name the role's model%s. (decision agent-model-cap)"
)


def _record_table(pointer_root):
    """The cells of each table line of the record, in file order, or None when the record cannot be read."""
    text = _role_record_text(pointer_root)
    if text is None:
        return None
    return [[cell.strip() for cell in line.strip().strip("|").split("|")]
            for line in text.splitlines() if line.lstrip().startswith("|")]


def _role_rows(pointer_root):
    """[(role, model word, effort cell)] for each role of each role row of the record, in file order, or None when the
    record cannot be read. A row names roles in its first cell and a ranked model in its second; a row that names
    neither is left out. The effort cell is the third cell as written ("" when the row has none). The one parser of the
    role rows, shared by role_model_table and role_effort_table."""
    lines = _record_table(pointer_root)
    if lines is None:
        return None
    rows = []
    for cells in lines:
        if len(cells) < 2:
            continue
        names = [part.strip() for part in ROLE_PARENTHETICAL.sub("", cells[0]).replace("`", "").split(",")]
        word = ROLE_FIRST_WORD.match(cells[1].replace("`", ""))
        if not all(ROLE_WORD.match(name) for name in names) or not word or word.group(1).lower() not in ROLE_MODEL_RANK:
            continue
        rows.extend((name, word.group(1).lower(), cells[2] if len(cells) > 2 else "") for name in names)
    return rows


def role_model_table(pointer_root):
    """{role: first word of its Model cell} read from the pointer checkout's decision record, or None when the
    record is missing, not text, or holds no row. The one reader of the table."""
    table = {}
    for name, model, _ in _role_rows(pointer_root) or ():
        table.setdefault(name, model)
    return table or None


# THE JUDGE ROWS (decision agent-model-cap, "All should be in one spot only"). A row of the model table that names a judge or a
# model call by its first cell gives that call's model and effort. The key is the first cell before its `(`, lowercase
# (`prose judge`). Each Python call of invoke_model passes `row='<key>'` and types no model or effort; the call reads both when it
# runs, so one edit of the record changes the call, and lint/check_agent_models.py compares the copies that cannot read it (a mod, an
# argv, settings.json env). Cost: one more read of the record per model call.
# THE FALLBACK. A call reads the pointer checkout's record, then the record of the clone that holds this file; only when neither can be read
# (no pointer and no record beside the code; no row for the key in either) it runs on JUDGE_FALLBACK_MODEL at JUDGE_FALLBACK_EFFORT and says so once on stderr. Haiku is never above a row's model.
JUDGE_FALLBACK_MODEL = "haiku"
JUDGE_FALLBACK_EFFORT = "xhigh"
JUDGE_KEY_CUT = re.compile(r"\s*\(")
JUDGE_MODEL_WORD = re.compile(r"[A-Za-z][A-Za-z0-9.-]*$")
JUDGE_FALLBACK_SAID = set()


def judge_row_key(cell):
    """The key of a row from its first cell: the text before the first `(`, backticks dropped, spaces joined, lowercase."""
    return " ".join(JUDGE_KEY_CUT.split(cell.replace("`", ""), 1)[0].split()).lower()


def judge_row_cells(pointer_root):
    """[(key, model, effort, cells)] for each row of the record that gives a model, in file order, or None when the record cannot be
    read. The model is the text of the second cell before its first comma when that is one ranked model name (`sonnet`, `claude-opus-5-5`).
    The effort is the first word of the third cell when it is an effort level, else None (`model default`, `n/a`). `cells` is the row's
    cells as written. The one parser of the judge rows, on the text of role_model_table."""
    lines = _record_table(pointer_root)
    if lines is None:
        return None
    rows = []
    for cells in lines:
        if len(cells) < 3:
            continue
        model = cells[1].replace("`", "").split(",")[0].strip()
        if not JUDGE_MODEL_WORD.match(model) or role_model_rank(model) is None:
            continue
        word = ROLE_FIRST_WORD.match(cells[2].replace("`", ""))
        effort = word.group(1).lower() if word and word.group(1).lower() in EFFORT_LEVELS else None
        rows.append((judge_row_key(cells[0]), model, effort, cells))
    return rows


def judge_rows(pointer_root):
    """{key: (model, effort)} of judge_row_cells, the first row for a key winning, or None when the record cannot be read."""
    rows = judge_row_cells(pointer_root)
    if rows is None:
        return None
    table = {}
    for key, model, effort, _ in rows:
        table.setdefault(key, (model, effort))
    return table


def judge_model_effort(key):
    """(model, effort) of judge row `key`, read when the call runs: from the pointer checkout's record, else from the record of the
    clone that holds this file (hooks/ and docs/decisions/ sit in one clone, and a symlinked hooks/ resolves to it), else
    (JUDGE_FALLBACK_MODEL, JUDGE_FALLBACK_EFFORT) with one stderr line that says `fallback`. One file read per source; a source with no
    record or no such row is passed over."""
    import sys
    whys = []
    try:
        clone = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
        pointer = pointer_checkout()
        for name, root in (("rules pointer", pointer), ("this clone", clone)):
            if not root:
                whys.append("no %s" % name)
            elif name == "this clone" and os.path.normcase(root) == os.path.normcase(pointer or ""):
                continue  # the pointer is this clone: its record was read once already
            else:
                rows = judge_rows(root)
                if rows is not None and key.lower() in rows:
                    return rows[key.lower()]
                whys.append("%s has %s" % (name, "no model record" if rows is None else "no row for it"))
    except Exception as exc:  # a judge never dies for the table
        whys.append("%s: %s" % (type(exc).__name__, exc))
    if key not in JUDGE_FALLBACK_SAID:
        JUDGE_FALLBACK_SAID.add(key)
        print("judge row %r: %s, so its call runs on the fallback %s at %s (hooks/guard_agent_spawn.py)."
              % (key, "; ".join(whys), JUDGE_FALLBACK_MODEL, JUDGE_FALLBACK_EFFORT), file=sys.stderr)
    return JUDGE_FALLBACK_MODEL, JUDGE_FALLBACK_EFFORT


# THE ROUND ROWS (decision agent-model-cap, "The round rows"). A table under the header `Role | Round | Model | Effort` names the
# model of each round: the key is (role, round), the round a number or "fix verifier". role_round_table is the one reader; the merge tool
# reads it through the guard's helpers. A row the record lacks, or one whose model has no rank, falls back to
# ROLE_ROUND_FALLBACK (sonnet for a reviewer's later rounds and fix verifier; no row for the reviewer's first round, which runs its role row, nor for the builder's third try, which runs its role row, sonnet (owner item 893)). Cost: one more read of the record per spawn.
ROLE_ROUND_HEADER = ["role", "round", "model", "effort"]
ROLE_ROUND_CELL = re.compile(r"(\d+|fix verifier)$")
ROLE_ROUND_FIX = "fix verifier"
ROLE_ROUND_EXACT = ("2",)  # the second round above its row is refused at the step-up, where only a typed override lifts it; a later round above its row falls to the Opus ceiling
ROLE_ROUND_FALLBACK = dict([(("reviewer", n), "sonnet") for n in ROLE_REVIEWER_FREE_ROUNDS]
                           + [(("reviewer", ROLE_ROUND_FIX), "sonnet")])


def _role_record_text(pointer_root):
    """The text of the model record in the pointer checkout, or None when it is missing or not text. The one file read of the
    record, shared by role_model_table and role_round_rows."""
    if not pointer_root:
        return None
    layout = _layout_module()
    try:
        folder = layout.layout()["kinds"]["decisions"]["path"].strip("/")
        with open(os.path.join(pointer_root, *folder.split("/"), ROLE_TABLE_FILE), encoding="utf-8") as handle:
            return handle.read(ROLE_TABLE_MAX)
    except (OSError, ValueError, layout.LayoutError):
        return None


def role_round_rows(pointer_root):
    """[(role, round, model word, row text)] for each row of the record's round table, the model word as written (lowercase,
    ranked or not), or None when the record cannot be read. A row whose Round cell is neither a number nor `fix verifier` names no round and is left out. Only the table under the round header is read: other four-cell tables are not."""
    text = _role_record_text(pointer_root)
    if text is None:
        return None
    rows, inside = [], False
    for line in text.splitlines():
        if not line.lstrip().startswith("|"):
            inside = False
            continue
        cells = [cell.strip().replace("`", "") for cell in line.strip().strip("|").split("|")]
        if [cell.lower() for cell in cells] == ROLE_ROUND_HEADER:
            inside = True
            continue
        if not inside or len(cells) < 3:
            continue
        cell = ROLE_ROUND_CELL.match(cells[1].lower())
        word = ROLE_FIRST_WORD.match(cells[2])
        if cell and word:
            rows.append((cells[0].lower(), cell.group(1), word.group(1).lower(), line.strip()))
    return rows


def role_round_table(pointer_root):
    """{(role, round): model word} of the record's round rows, the first row for a key winning, or None when the record
    cannot be read or holds no round row. The one reader of the round rows."""
    rows = role_round_rows(pointer_root)
    table = {}
    for role, n, word, _ in rows or ():
        table.setdefault((role, n), word)
    return table or None


def role_round_model(rounds, role, n):
    """The model word the round row (role, n) names, from `rounds` (role_round_table's read, or None) and else from
    ROLE_ROUND_FALLBACK; None when neither holds a row. A record row whose model has no rank is skipped, as lint reports it."""
    word = (rounds or {}).get((role, n))
    if word in ROLE_MODEL_RANK:
        return word
    return ROLE_ROUND_FALLBACK.get((role, n))


def row_effort(cell) -> str:
    """The effort level an Effort cell names, its first word when EFFORT_LEVELS holds it, else "" (`model default`, `n/a`)."""
    word = ROLE_FIRST_WORD.match(cell.replace("`", ""))
    level = word.group(1).lower() if word else ""
    return level if level in EFFORT_LEVELS else ""


# The audit Explore row's key (judge_row_key of its first cell). Its Model cell names two models, so judge_row_cells leaves it out.
AUDIT_EXPLORE_ROW_KEY = "explore that audits or judges meaning, not a plain search"


def audit_explore_row(pointer_root):
    """(model, effort) of the audit Explore row, the model the first word of its Model cell, or None when the record holds
    no such row."""
    for cells in _record_table(pointer_root) or ():
        if len(cells) > 2 and judge_row_key(cells[0]) == AUDIT_EXPLORE_ROW_KEY:
            word = ROLE_FIRST_WORD.match(cells[1].replace("`", ""))
            if word and word.group(1).lower() in ROLE_MODEL_RANK:
                return word.group(1).lower(), row_effort(cells[2])
    return None


def spawn_row(pointer_root, role, prompt):
    """(model, effort) of the row a spawn of `role` (as the table spells it) runs on, "" for what no row gives. In order:
    the marked round row (a reviewer's `Fix check`, else the highest `Round N of 3` of the brief), the audit Explore row
    for an Explore on an audit brief, and the role row. A round with no row and
    no ROLE_ROUND_FALLBACK falls through. The one pick of a spawn's row, for the fill and the role model check."""
    name = role_key(role)
    rounds = [number for marker, number in brief_markers(prompt) if marker.lower() == "round"]
    if name == "reviewer" and ("fixcheck", None) in marker_hits(prompt):
        rounds = [ROLE_ROUND_FIX]
    if rounds:
        n = ROLE_ROUND_FIX if rounds == [ROLE_ROUND_FIX] else max(rounds, key=int)
        model = role_round_model(role_round_table(pointer_root), name, n)
        if model:
            rows = role_round_rows(pointer_root) or ()
            line = next((text for row_role, row_n, _, text in rows if (row_role, row_n) == (name, n)), "")
            cells = line.strip("|").split("|")
            return model, row_effort(cells[3]) if len(cells) > 3 else ""
    if role == EXPLORE_ROLE and ("audit", None) in marker_hits(prompt):
        row = audit_explore_row(pointer_root)
        if row:
            return row
    for row_role, model, effort in _role_rows(pointer_root) or ():
        if row_role == role:
            return model, row_effort(effort)
    return "", ""


def spawn_fill(tool: str, tool_input):
    """The input of an Agent or Task call with the `model` and `effort` it does not name set from its row (spawn_row), or
    None when nothing is filled: another tool, no `subagent_type`, an unreadable record, or no row. A model the floor or
    the Opus ceiling would refuse under the call's own spelling of the role is not filled. A Workflow agent() call is not
    filled: its input is a script."""
    if tool not in SPAWN_TOOLS or not str(tool_input.get("subagent_type") or "").strip():
        return None
    named = str(tool_input.get("model") or "").strip()
    if named and tool_input.get("effort"):
        return None
    pointer = pointer_checkout()
    table = role_model_table(pointer)
    if table is None:
        return None
    model, effort = spawn_row(pointer, role_name(table, tool_input.get("subagent_type")), tool_input.get("prompt"))
    filled = {}
    if model and not named:
        tried = dict(tool_input, model=model)
        if not floor_hit(tool, tried) and not opus_without_grant(tried):
            filled["model"] = model
    if effort and not tool_input.get("effort"):
        filled["effort"] = effort
    return dict(tool_input, **filled) if filled else None


def frontmatter_scalar(raw):
    """A frontmatter value without its quotes or a trailing ` # comment`, "" when nothing is left. A value that is only
    a comment (`# sonnet`) or an unquoted YAML null (`~`, `null`) holds no value. The one reader of a scalar's text."""
    raw = str(raw).strip()
    if raw[:1] in ("'", '"'):
        close = raw.find(raw[0], 1)
        return raw[1:close] if close > 0 else raw[1:]
    value = re.split(r"(?:^|\s)#", raw, maxsplit=1)[0].strip()
    return "" if value.lower() in ("~", "null") else value


def role_model_rank(model):
    """The index in ROLE_MODEL_RANK of the family a model name holds (`claude-opus-5-5`, `Haiku`), the highest family
    when a name holds more than one, or None when it holds none. The value is read without a trailing comment
    (frontmatter_scalar), so a family word in a comment never counts. The one normaliser of a model name to its family."""
    value = frontmatter_scalar(model).lower()
    return next((rank for rank, word in reversed(list(enumerate(ROLE_MODEL_RANK))) if word in value), None)


def frontmatter_keys(lines):
    """The top-level keys of frontmatter lines (the text between the two `---` lines): {key: raw value}, the first of
    a key wins. An indented line is a continuation of the key above it (a block scalar), never a key. Values stay raw:
    the caller strips comments and quotes. The one parser of agent frontmatter keys."""
    keys = {}
    for line in lines:
        if line[:1].isspace():
            continue
        key, _, value = line.partition(":")
        keys.setdefault(key.strip(), value.strip())
    return keys


def role_agent_keys(pointer_root):
    """Yield the frontmatter keys of each agents/*.md file in the pointer checkout, one dict per file with
    frontmatter, in file order, one file read at a time. Raises OSError when the folder or a file cannot be read, so
    a caller that stops early never reads the files after its match. The reader of agent frontmatter for the role
    rules. In lint/check_agent_models.py, main() reads the same files and passes their frontmatter to frontmatter_keys
    for its pin check."""
    folder = os.path.join(pointer_root, "agents")
    for name in sorted(name for name in os.listdir(folder) if name.endswith(".md")):
        try:
            with open(os.path.join(folder, name), encoding="utf-8") as handle:
                lines = handle.read(ROLE_TABLE_MAX).splitlines()
        except ValueError as exc:
            raise OSError("agent file is not text: %s" % name) from exc
        if not lines or lines[0].strip() != "---":
            continue
        end = next((n for n, line in enumerate(lines[1:], 1) if line.strip() == "---"), len(lines))
        yield frontmatter_keys(lines[1:end])


def role_has_model_pin(pointer_root, role):
    """True when an agent file in the pointer checkout's agents folder names this role and pins a `model:` in its
    frontmatter, False when none does, None when the folder cannot be read."""
    try:
        for keys in role_agent_keys(pointer_root):
            if keys.get("name", "").lower() == role.lower() and frontmatter_scalar(keys.get("model", "")):
                return True
    except OSError:
        return None
    return False


def role_key(subagent_type) -> str:
    """The role a spawn names, without case and without surrounding space; an empty role is the default role. The one
    normaliser in this file: role_name and opus_spawn_hit's Explore grant both read the role through it.
    hooks/call_judge.py explore_off_model folds the Explore role on its own."""
    return (str(subagent_type or "").strip() or ROLE_DEFAULT).lower()


def role_name(table, subagent_type) -> str:
    """The role a spawn names, as the table spells it: matched without case and without surrounding space.
    A role the table lacks keeps its own spelling, stripped. An empty role is the default role."""
    role = str(subagent_type or "").strip() or ROLE_DEFAULT
    return next((name for name in table if role_key(name) == role_key(role)), role)


# A Workflow spawn whose brief the scan could not read carries BRIEF_UNREAD. The role-model refusal (role_model_one) and the
# Opus-ceiling refusal for a role other than builder or Explore add BRIEF_LITERAL_REMEDY: no marker grants a builder or an
# Explore Opus (an Audit: marker lifts an Explore only to Sonnet), so a readable brief would not lift their Opus refusal. The remedy stays lowercase mid-sentence, so both refusals carry the same words.
BRIEF_UNREAD = "brief_unread"
WORKFLOW_NO_MODEL = "workflow_no_model"   # set on a spawn_inputs yield for a Workflow call with a literal agentType and no model key
WORKFLOW_ROLELESS = "workflow_roleless"   # also set on a yield with no agentType at all (only for a call judged under a model hold)
BRIEF_LITERAL_REMEDY = "write the brief as a literal string so the marker is readable"


def spawn_inputs(tool: str, tool_input, roleless=False, loop_roles=False):
    """Yield each spawn a call makes, shaped as an Agent input (`subagent_type`, `model`, `prompt`). An Agent or Task
    call is one spawn. A Workflow script yields one per agent() call that names a model, with agentType as the role
    and the model read from the script, so the role and Opus checks judge it as they judge an Agent spawn
    (decision agent-model-cap). A call with a literal agentType, no `model` key and no spread yields too, with
    WORKFLOW_NO_MODEL set and an empty model: role_model_one refuses it when the role has a row and the Workflow default (ROLE_WORKFLOW_MODEL_ENV) is unset or not that row's model. A brief the scan cannot read (a variable, or a prompt key beside a spread) carries no
    marker and grants nothing, so the spawn is judged with an empty brief and BRIEF_UNREAD set, and its refusal names
    BRIEF_LITERAL_REMEDY (but not a builder's or an Explore's Opus refusal), so the author can make the marker readable. A
    call whose model or agentType the scan cannot read is skipped, and so is one with no model and no literal
    agentType, or with a spread that may hold the model: a static read never guesses a role or a model. A shorthand or a spread with no literal agentType may set the role, so it is unread;
    a literal agentType beside a spread is read. With `loop_roles` (the Opus ceiling only), an agentType that is a bare name which a
    `for (const NAME of ['a', 'b'])` loop, or a `['a', 'b'].map((NAME) => ...)` or `.forEach` call, of the script binds to string literals is read from it: one spawn per role. step_up_hit still skips an unread brief, as a marker it cannot read
    has no round to check. Other tools yield nothing. With `roleless`, a call with no `model` key, no spread and no
    agentType yields too (the general-purpose role, WORKFLOW_ROLELESS set), for the owner's model hold, which judges the
    model such a call is served; every other caller leaves it out."""
    if tool in SPAWN_TOOLS:
        yield tool_input
    elif tool == WORKFLOW_TOOL and isinstance(tool_input.get("script"), str):
        for prompt, bodies in script_agent_calls(tool_input["script"]):
            keys, unseen = {}, set()
            for k, u, _ in bodies:
                keys.update(k)
                unseen |= u
            if loop_roles and "model" not in unseen and keys.get("model"):
                bound = next((item.split("=", 1)[1] for item in sorted(unseen) if item.startswith(SCRIPT_BOUND % ("agentType", ""))), None)
                roles = script_loop_roles(tool_input["script"], bound) if bound else None
                if roles:  # the role is a loop's literal, so each one is judged as the plain spawn it is
                    for role in roles:
                        yield {"subagent_type": role, "model": keys["model"], "prompt": prompt or "", BRIEF_UNREAD: prompt is None}
                    continue
            if unseen & {"model", "agentType"}:
                continue
            if not keys.get("model"):
                if "model" not in keys and "..." not in unseen and keys.get("agentType"):
                    yield {"subagent_type": keys["agentType"], "model": "", "prompt": prompt or "",
                           BRIEF_UNREAD: prompt is None, WORKFLOW_NO_MODEL: True}
                elif roleless and "model" not in keys and "..." not in unseen:
                    yield {"subagent_type": None, "model": "", "prompt": prompt or "",
                           BRIEF_UNREAD: prompt is None, WORKFLOW_NO_MODEL: True, WORKFLOW_ROLELESS: True}
                continue
            if "..." in unseen and "agentType" not in keys:
                continue
            yield {"subagent_type": keys.get("agentType"), "model": keys["model"], "prompt": prompt or "",
                   BRIEF_UNREAD: prompt is None}


def loop_where(tool_input, role) -> str:
    """The sentence that names a role and the line of the script loop that binds it, for a refusal of a Workflow spawn whose role a literal
    loop of the script binds (spawn_inputs reads it from there); "" when no loop binds that role."""
    script = tool_input.get("script") if isinstance(tool_input, dict) else None
    if not isinstance(script, str) or not role:
        return ""
    for _prompt, bodies in script_agent_calls(script):
        for _keys, unseen, _literals in bodies:
            for item in sorted(unseen):
                if item.startswith(SCRIPT_BOUND % ("agentType", "")):
                    for name, line in script_loop_hits(script, item.split("=", 1)[1]) or ():
                        if name == role:
                            return " The loop at line %d of the script binds the role %s." % (line, role)
    return ""


def role_model_check(tool: str, tool_input, hold=None, granted=None):
    """(reason, matched, unread) for the spawns of an Agent, Task or Workflow call against their roles' rows: the
    first refusal, else the first unread. `hold` is the session's live model hold (override.model_override), which
    replaces the row of the roles it covers with its model as the ceiling (role_hold_verdict). `granted(model, role)`
    is true when the owner's typed word names that model, which lets it run below the row. Cost: one table read per
    spawn."""
    unread = ("", "", False)
    for spawn in spawn_inputs(tool, tool_input, hold is not None):
        verdict = role_model_one(spawn, hold, tool in SPAWN_TOOLS, granted)
        if verdict[0]:
            reason, matched, unread_here = verdict
            return reason, matched, unread_here
        if verdict[2] and not unread[2]:
            unread = verdict
    return unread


def reviewer_round_models(rounds, prompt):
    """The model words of the round rows a reviewer brief invokes: the row of each `Round N of 3` marker, and the fix verifier row
    on a fix verifier brief. A row the table lacks gives no word, so a brief with no marker gives none."""
    words = [role_round_model(rounds, "reviewer", n) for kind, n in brief_markers(prompt) if kind.lower() == "round"]
    if ("fixcheck", None) in marker_hits(prompt):
        words.append(role_round_model(rounds, "reviewer", ROLE_ROUND_FIX))
    return [word for word in words if word]


def reviewer_lift_models(rounds, prompt):
    """The model words that lift a reviewer spawn above its role row: reviewer_round_models, and the first round's row for a brief that is
    the first round's (no later round, no fix verifier). Only the model check reads it: a model hold exempts a later round or a fix verifier,
    never a first-round brief (hold_exempt reads reviewer_round_models)."""
    words = reviewer_round_models(rounds, prompt)
    first = role_round_model(rounds, "reviewer", "1")
    return words + [first] if first and not fix_verifier_or_later_round(prompt) else words


def reviewer_free_rounds(rounds, row):
    """The rounds whose round row for a reviewer is above `row` (the reviewer's role-row model), in order: the rounds a
    `Round N of 3` marker lifts a reviewer. The first round is in it only when its first-round row is above the role's row."""
    rank = ROLE_MODEL_RANK.index(row)
    found = {n for role, n in set(ROLE_ROUND_FALLBACK) | set(rounds or ())
             if role == "reviewer" and n.isdigit()
             and (word := role_round_model(rounds, role, n)) and ROLE_MODEL_RANK.index(word) > rank}
    return tuple(sorted(found, key=int))


ROLE_HOLD_REASON = (
    "Rule (configuration): the owner named %s%s: run this spawn on %s. Remedy: set model %s on it (a Workflow agent(): in the "
    "call's options). If that blocks the task, say so in your report; his `no %s` ends it. (decision agent-model-cap)"
)


def hold_covers_role(hold, role) -> bool:
    """True when the model hold (override.model_override) covers a spawn of `role`: it names no role, or names this one."""
    held = hold.get("role")
    return held is None or role_key(role) in (held if isinstance(held, list) else [held])


def owner_holds(hold, role, rank) -> bool:
    """True when the owner's judged model hold covers `role` and names the model of `rank`. An exempt role keeps its row
    under a hold that names no role (hold_exempt), and may still run the model he named."""
    return bool(isinstance(hold, dict) and hold.get("judged") and hold_covers_role(hold, role)
                and role_model_rank(hold.get("model")) == rank)


def hold_exempt(spawn, role, rounds) -> bool:
    """True for a spawn the main rows already free from the row it runs under: a standing Opus role, an Explore on an audit
    brief, a reviewer whose brief names a later round or a fix verifier. A hold that names no role leaves
    these as they are; a role the hold names is followed, exempt or not."""
    brief = spawn.get("prompt")
    return (spawn.get("subagent_type") in OPUS_STANDING_ROLES
            or (role_key(role) == role_key(EXPLORE_ROLE) and ("audit", None) in marker_hits(brief))
            or (role == "reviewer" and bool(reviewer_round_models(rounds, brief))))


def role_hold_verdict(hold, spawn, role, model, rounds):
    """The owner's model hold against one spawn: None to leave the spawn to its role's row, else (reason, matched, unread).
    Only a judged hold (override._read_hold `judged`: the file names its model) is a ceiling. An old keyword file left on
    disk writes no model; it lifts the Opus spawn refusal alone and never the role row of a non-Opus spawn.
    The hold's model replaces the row of every role it covers as the ceiling (hold_covers_role; hold_exempt spawns stay on
    their rows when the hold names no role). A spawn above the ceiling is refused with the model and the time of his word;
    one at or below it passes, even where its row would refuse it. A spawn on Opus or Fable is left to opus_spawn_hit,
    which the hold lifts only when it holds that model. A Workflow agent() with no `model` is served the Workflow default
    (ROLE_WORKFLOW_MODEL_ENV): it is judged on that model, and passes to its row when it is within the ceiling. An Agent
    spawn with no model is not judged here: its default is read nowhere in this call."""
    if (not hold.get("judged") or not hold_covers_role(hold, role)
            or (hold.get("role") is None and hold_exempt(spawn, role, rounds))):
        return None
    served = model or (os.environ.get(ROLE_WORKFLOW_MODEL_ENV, "").strip() if spawn.get(WORKFLOW_NO_MODEL) else "")
    if not served or "opus" in served.lower() or "fable" in served.lower():
        return None
    rank = role_model_rank(served)
    if rank is not None and rank <= ROLE_MODEL_RANK.index(hold["model"]):
        return ("", "", False) if model else None
    at = hold.get("at")
    import local_time  # lazy: the time line's own clock names the hour of his word
    when = " at " + local_time.central_hhmm(at) if at else ""
    return ROLE_HOLD_REASON % (hold["model"], when, hold["model"], hold["model"], hold["model"]), served, False


def role_model_one(tool_input, hold=None, agent_call=False, granted=None):
    """(reason, matched, unread) for one spawn against its role's row. `reason` is the deny, or "".
    `unread` is true when the table or the agent files could not be read: the spawn then passes. With no pointer checkout the rule stands down, silent. A spawn on Opus or Fable is left to
    opus_spawn_hit. An Explore on an audit brief
    (EXPLORE_AUDIT_MARKER), a reviewer on a later-round brief and a reviewer on a fix verifier brief
    (FIX_CHECK_MARKER) run above the row. Pure, so never_lifted may call it too.
    An above-row refusal is liftable by the general override (decision agent-model-cap); the
    no-model refusal (matched ROLE_NO_MODEL_MATCH...) is not, and never_lifted reads only that one.
    With `hold`, the owner's model hold is judged first (role_hold_verdict). With `agent_call` (an Agent or Task call,
    which the hook fills), a named model below the call's row (spawn_row) is refused too, unless his hold or his typed
    word (`granted`) names it."""
    pointer = pointer_checkout()
    if not pointer:
        return "", "", False  # no pointer checkout: nothing to read, as the pointer rules stand down
    table = role_model_table(pointer)
    if table is None:
        return "", pointer, True
    rounds = role_round_table(pointer)
    role = role_name(table, tool_input.get("subagent_type"))
    model = str(tool_input.get("model") or "").strip()
    if isinstance(hold, dict) and hold:  # a hold is the dict override.model_override reads; anything else is no hold
        held = role_hold_verdict(hold, tool_input, role, model, rounds)
        if held is not None:
            return held
        if tool_input.get(WORKFLOW_ROLELESS):
            return "", "", False  # judged only so the hold could see it: no row refuses a call that names no role
    if model:
        # What the hook would fill had the call named no model; a Workflow agent() call is never filled.
        filled = agent_call and hook_fill_model(pointer, table, tool_input.get("subagent_type"), tool_input.get("prompt"))
        if "fable" in model.lower():
            return "", "", False  # the Opus ceiling refuses it with no hold of his (opus_spawn_hit), as it refuses Opus
        top = ROLE_MODEL_RANK.index("opus")
        named = role_model_rank(model)
        row = table.get(role)
        if named is None or named > top:
            # A model the table does not rank is above every row below the top rank. Its own rank is unruled, so none is guessed.
            named = top if row == ROLE_MODEL_RANK[top] else top + 1
        if named == top or row is None:
            return "", "", False
        if agent_call:
            want = spawn_row(pointer, role, tool_input.get("prompt"))[0]
            if (want and role_model_rank(want) > named and not owner_holds(hold, role, named)
                    and not (granted and granted(model, role))):
                remedy = ROLE_BELOW_FILLED_REMEDY if filled else ROLE_BELOW_UNFILLED_REMEDY
                return ROLE_BELOW_REASON % (want, remedy.format(model=want)), model, False
        if role == EXPLORE_ROLE and named < top and ("audit", None) in marker_hits(tool_input.get("prompt")):
            return "", "", False
        if role == "reviewer" and any(role_model_rank(word) >= named
                                      for word in reviewer_lift_models(rounds, tool_input.get("prompt"))):
            return "", "", False
        if named > ROLE_MODEL_RANK.index(row):
            extra = ""
            if role == EXPLORE_ROLE and named < top:
                extra = ROLE_EXPLORE_AUDIT_REMEDY % EXPLORE_AUDIT_MARKER
            if role == "reviewer":
                free = reviewer_free_rounds(rounds, row)
                if free:  # with no round row above the reviewer's row no marker lifts anything, so the refusal names none
                    extra = ROLE_REVIEWER_ROUND_REMEDY % (" or ".join(free), ", ".join("`Round %s of 3`" % n for n in free))
                    extra += ROLE_REVIEWER_FIX_VERIFIER_REMEDY % (FIX_CHECK_MARKER, " or ".join(free))  # glossary-ok: the line keeps its names; only the rounds came from the rows
            if tool_input.get(BRIEF_UNREAD):
                extra += ", or " + BRIEF_LITERAL_REMEDY
            if role == "reviewer":
                extra += ROLE_TEST_AUTHOR_NOTE if "1" in free else ROLE_REVIEWER_FIRST_ROUND_NOTE
            remedy = ROLE_ABOVE_FILLED_REMEDY if filled else ROLE_ABOVE_UNFILLED_REMEDY
            return ROLE_MODEL_REASON % (remedy.format(model=row), extra), model, False
        return "", "", False
    if tool_input.get(WORKFLOW_NO_MODEL):
        if role not in table:
            return "", "", False
        served = role_model_rank(os.environ.get(ROLE_WORKFLOW_MODEL_ENV, ""))
        if served is not None and served == role_model_rank(table[role]):
            return "", "", False  # the Workflow default is the role's own row
        return (ROLE_WORKFLOW_NO_MODEL_REASON % ("" if table[role] == ROLE_MODEL_RANK[0] else " (%s)" % table[role]),
                ROLE_NO_MODEL_MATCH + role, False)
    if os.environ.get(ROLE_MODEL_ENV, "").strip():
        return "", "", False
    pinned = role_has_model_pin(pointer, role)
    if pinned is None:
        return "", pointer, True
    if pinned:
        return "", "", False
    row = table.get(role, "sonnet")
    # A remedy never names Haiku: a role on a Haiku row has an agent file that pins it, so it rarely gets here.
    return ROLE_NO_MODEL_REASON % ("" if row == ROLE_MODEL_RANK[0] else " (%s)" % row), ROLE_NO_MODEL_MATCH + role, False


OPUS_STANDING_ROLES = ("Plan", "designer", REFUTER_ROLE)
MODEL_SPAWN_HEAD = (
    "Rule (configuration): this spawn sets model %s, above its role's model. That model runs only on the owner's own "
    "typed words that name it for this spawn, or his `override`"
)
# Opus only: Plan, the designer and the refuter are Opus grants, and none covers Fable. An audit Explore is Sonnet only.
MODEL_SPAWN_STANDING = ", except Plan, the designer and the refuter"
# The remedy ends the tail. The hook fills a model only for a role with a row in a readable record (hook_fill_model).
MODEL_SPAWN_FILLED = "drop the model field and the spawn hook fills it (a Workflow agent() names it)"
MODEL_SPAWN_UNFILLED = ("name a role with a row in the role table and drop the model field, since the hook sets a model only "
                        "for a role that has one (a Workflow agent() names it)")
MODEL_SPAWN_TAIL = (
    " (decision agent-model-cap). A step grant lifts the model its words name. Remedy: run this spawn on the role's "
    "model now: %s. Do not ask the owner "
    "for the model. If he named a model for this work, say in your report that his word did not hold."
)


def model_spawn_reason(model: str, role="", prompt=None) -> str:
    """The agent-model-cap refusal for a spawn on `model` (Opus or Fable), built from the parts above so the two share one
    text. Only an Opus spawn names the standing grants; no standing grant lifts Fable. `role` is the
    spawn's subagent_type and `prompt` its brief: the remedy says the hook fills the model only when hook_fill_model returns
    one for them, so a role with no row (Planner), no role, or no readable record gets the unfilled remedy."""
    standing = "" if "fable" in model.lower() else MODEL_SPAWN_STANDING
    pointer = pointer_checkout()
    filled = hook_fill_model(pointer, role_model_table(pointer), role, prompt)
    remedy = MODEL_SPAWN_FILLED if filled else MODEL_SPAWN_UNFILLED
    return MODEL_SPAWN_HEAD % model + standing + MODEL_SPAWN_TAIL % remedy


WORKFLOW_TOOL = "Workflow"  # the script tool that starts agents; with SPAWN_TOOLS, the call names that spawn one (lint/report_guard.py reads it too)


def lift_passed_hit(tool: str, cwd: str) -> str:
    """The settings file whose cap lift is past its deadline, for an Agent, Task or Workflow spawn, else "". The reader is
    guard_model_cap's lift_past_deadline; a file it cannot read gives "" and leaves the call to config_watch's own sweep."""
    return lift_past_deadline(cwd) if tool in SPAWN_TOOLS or tool == WORKFLOW_TOOL else ""


# NO FIX VERIFIER AFTER A CLEAN MERGE OF MAIN (rule fix-verifier-clean-merge, decision pr-review-record). Cost: no git
# unless a reviewer brief carries the marker, two commit tokens and no `Owed because:` line. Then one cat-file, one
# merge-base, the default-branch reads, one log, and per merge walked one ancestry read (plus a shallow probe on "not an
# ancestor") and one merge-tree, which writes the merged objects to the object store. Each read stops on a hang, and a
# read that fails allows.
FIX_VERIFIER_TOKEN = re.compile(r"\b[0-9a-f]{7,40}\b", re.IGNORECASE)
# A pass word counts only right after a review word: a lint or CI pass on a commit does not make it a reviewed commit.
FIX_VERIFIER_REVIEWED = re.compile(
    r"\b(?:reviewed[ \t]+head|(?<!\bno )(?:round[ \t]+\d|review(?:er)?|fix[ \t]+(?:verifier|check))[ \t]+"
    r"(?:passed(?:[ \t]+(?:on|head))?|pass[ \t]+on))[ \t:`]*([0-9a-f]{7,40})\b", re.IGNORECASE)
# An agent's worktree name and a UUID hold hex words that are no commit.
FIX_VERIFIER_NOT_COMMITS = re.compile(
    r"\bagent-[0-9a-f]+\b|\b[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\b", re.IGNORECASE)
FIX_VERIFIER_OWED = re.compile(r"^[ \t]*Owed because:[ \t]*\S", re.MULTILINE)
FIX_VERIFIER_CLEAN_MERGE_REASON = (
    "Only clean merges of main sit between %s and the live head %s, so no fix verifier is "
    "owed (decision pr-review-record). If the first of these two passed review, go on to the merge. If it is a fix that "  # glossary-ok: the record's slug
    "nobody verified, or the newest review log is a FAIL that main's merge fixes, add a brief line "
    "`Owed because: <reason>`.")


def reviewed_under_clean_merges(where: str, brief: str, tokens: list):
    """(reviewed commit, live head) when the first-parent line from the live head reaches the brief's reviewed commits
    over clean merges of origin's default branch alone, else None. Any read that fails gives None."""
    from guard_paths import merge_tree  # imported here: guard_paths loads the diff rules, which only this walk needs
    hang = git_reads.silence_window()

    def lines(*args, stdin=None):
        done = git_reads._git(where, *args, stdin=stdin, hang=hang)
        return [] if done is None or done.returncode != 0 else done.stdout.splitlines()

    found = [line.split() for line in
             lines("cat-file", "--batch-check", stdin="".join(token + "^{commit}\n" for token in tokens))]
    if len(found) != len(tokens) or any(len(f) != 3 or f[1] != "commit" for f in found):
        return None
    commits = dict(zip(tokens, (f[0] for f in found)))
    named = set(commits.values())
    tips = lines("merge-base", "--independent", *sorted(named)) if len(named) > 1 else []
    base = git_reads.resolve_default_base(where) if len(tips) == 1 else None
    if not base or not base.startswith("origin/"):
        return None
    live = tips[0]
    # A labelled commit is enough on its own; with no label, every other named commit must be reached.
    labelled = {commits.get(token.lower()) for token in FIX_VERIFIER_REVIEWED.findall(brief)} - {None, live}
    targets = labelled or named - {live}
    for line in lines("log", "--no-show-signature", "--first-parent", "--format=%H %T %P", live, "--not", base, "--"):
        commit, tree, *parents = line.split()
        if commit in targets:
            targets.remove(commit)
            if labelled or not targets:
                return commit, live
        if not (len(parents) == 2 and git_reads.branch_ancestry(where, base, parents[1], hang=hang)[0] is True
                and merge_tree(where, *parents) == (tree, [])):
            return None
    return None


def fix_verifier_clean_merge_check(tool: str, tool_input, cwd: str):
    """(reason, matched) for the first reviewer spawn of the call that asks for a fix verifier across clean merges of main
    alone, else None."""
    for spawn in spawn_inputs(tool, tool_input):
        brief = spawn.get("prompt")
        if (role_key(spawn.get("subagent_type")) != "reviewer" or ("fixcheck", None) not in marker_hits(brief)
                or FIX_VERIFIER_OWED.search(brief)):
            continue
        # A token with no letter or no digit is a run id or a word, not a commit.
        tokens = sorted({t for t in map(str.lower, FIX_VERIFIER_TOKEN.findall(FIX_VERIFIER_NOT_COMMITS.sub(" ", brief)))
                         if not t.isdigit() and not t.isalpha()})
        reached = reviewed_under_clean_merges(cwd, brief, tokens) if len(tokens) > 1 and cwd else None
        if reached:
            return FIX_VERIFIER_CLEAN_MERGE_REASON % reached, "%s..%s" % reached
    return None


def hit(call):
    """Rule fix-verifier-clean-merge, run by guard.py's family dispatch. An override lifts it: the owner may mean the check."""
    unowed = fix_verifier_clean_merge_check(call.tool, call.tool_input, call.cwd)
    if unowed:
        guard_core.refuse(call.tool, "deny", "fix-verifier-clean-merge", unowed[0], unowed[1])


def opus_spawn_hit(tool: str, tool_input) -> tuple:
    """(model, role, brief_unread) of the first spawn in an Agent, Task or Workflow call that sets Opus with no standing grant,
    or sets Fable, else ("", "", False). `role` is the role the spawn names, "" for none. `brief_unread` is the spawn's BRIEF_UNREAD.
    A standing grant
    is the role Plan, designer or refuter (decision agent-model-cap).
    It is an Opus grant: a spawn on Fable has none (opus_without_grant). Any other spawn above its role's model is
    refused (decision agent-model-cap), a reviewer on Opus too. The one rule is the same for both models: the refusal is
    lifted by a held model on the spawn's own model, by a step grant whose words name it, or by an override
    (override.take), so never_lifted does not read it."""
    for spawn in spawn_inputs(tool, tool_input, loop_roles=True):
        if opus_without_grant(spawn):
            return str(spawn.get("model")), str(spawn.get("subagent_type") or ""), bool(spawn.get(BRIEF_UNREAD))
    return "", "", False


def opus_without_grant(tool_input) -> bool:
    """True when the spawn sets Opus with no standing grant, or sets Fable. Fable ranks above Opus and needs the owner's
    grant as Opus does, but no standing role or marker covers it: only his word for Fable (a held Fable or a step grant
    whose words name it, override.take on the spawn's own model) or his `override` lifts it."""
    if "fable" in str(tool_input.get("model") or "").lower():
        return True
    if "opus" not in str(tool_input.get("model") or "").lower():
        return False
    role = tool_input.get("subagent_type")
    if role in OPUS_STANDING_ROLES:
        return False
    return True
