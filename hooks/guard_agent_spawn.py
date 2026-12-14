"""The guard's agent-spawn family: the model each Agent, Task or Workflow spawn may run on.

guard.py is the only entry point, and it calls these checks in its fixed order. The family holds the brief marker
scanner, the step-up check (rule roles-third-round-steps-up), the readers of the role rows and round rows in the model
record, the role model check (rules agent-role-model and agent-role-model-unread), the Opus ceiling and the cap lift
past its deadline (rule agent-model-cap), and the spawn reader the checks share.
Other files reach these names through `guard`. The rule index stays in guard.py's header.
"""
# INSTALL_ID = "uninstalled"

import os
import re

from guard_core import REFUTER_ROLE, layout_module as _layout_module
from guard_model_cap import lift_past_deadline
from guard_pointer import pointer_checkout
from guard_rule9 import SCRIPT_BOUND, SPAWN_TOOLS, script_agent_calls, script_loop_hits, script_loop_roles


# The one marker scanner reads shared_names.BRIEF_MARKERS; each row is compiled once, at import.
from shared_names import BRIEF_MARKERS  # noqa: E402  the one home of the marker rows
_MARKER_ROWS = tuple((kind, re.compile(text), position) for kind, text, position in BRIEF_MARKERS)


def brief_first_line(brief) -> str:
    """A brief's first non-blank line, or "" for a brief that is not text. The one home of the first-line pick."""
    if not isinstance(brief, str):
        return ""
    return next((line for line in brief.split("\n") if line.strip()), "")


def marker_scan(brief) -> list:
    """The [(kind, n)] markers of a brief, read from BRIEF_MARKERS, in the order a reader meets them: each "line-start"
    match in line order, then each "first-line" row's hit in table order. A "line-start" row reads every line of the
    brief; a "first-line" row reads the first non-blank line alone. n is the row's group 1, or None for a row with none
    (the audit marker). A brief that is not text has none. Pure: no I/O, no process, no file. The two positions read
    different spans of the brief (decision agent-model-cap); BRIEF_MARKERS says which row uses which."""
    if not isinstance(brief, str):
        return []
    first = brief_first_line(brief)
    starts, leads = [], []
    for kind, rx, position in _MARKER_ROWS:
        if position == "line-start":
            found = list(rx.finditer(brief))
            starts.extend((hit.start(), kind, hit.group(1) if rx.groups else None) for hit in found)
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
    that starts with the marker, or the brief's first line, counts. A missing model runs the env default, which is Sonnet for a builder; a reviewer's
    frontmatter model is haiku, so a reviewer on a later-round or fix-verifier brief must name sonnet. A reviewer on either that names Opus
    passes here and is refused by the Opus ceiling (opus_spawn_hit), so the remedy names Sonnet only (decision agent-model-cap)."""
    if tool in SPAWN_TOOLS and isinstance(tool_input.get("prompt"), str):
        return step_up_reason(tool_input["prompt"], tool_input.get("subagent_type"), tool_input.get("model"))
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


def step_up_reason(prompt: str, role, model, rounds=None) -> str:
    """The step-up refusal for a brief whose marker and model disagree, or "". The model each marker needs is its round row
    (role_round_model; `rounds` is role_round_table's read, read here when not given). The second round must name its row's model exactly.
    A later round, a fix verifier or a guard-marked reviewer brief must not name a model below its row; above it passes here, and the Opus ceiling judges Opus."""
    model = str(model or "").strip().lower()
    role = role_key(role)
    if rounds is None:
        rounds = role_round_table(pointer_checkout())
    named = role_model_rank(model) if model else None
    for kind, n in brief_markers(prompt):
        if role == "reviewer" and kind.lower() == "round" and n != "1":
            want = role_round_model(rounds, role, n)
            if want and (named is None or named < ROLE_MODEL_RANK.index(want)
                         or (n in ROLE_ROUND_EXACT and named > ROLE_MODEL_RANK.index(want))):
                return "Reviewer round %s runs on %s. Spawn it with model %s." % (n, want.capitalize(), want)
    if role == "reviewer" and ("fixcheck", None) in marker_hits(prompt):
        want = role_round_model(rounds, role, ROLE_ROUND_FIX)
        if want and (not model or (named is not None and named < ROLE_MODEL_RANK.index(want))):
            return "Reviewer fix verifier runs on %s. Spawn it with model %s." % (want.capitalize(), want)
    if role == "reviewer" and review_guard_marked(prompt):
        want = role_round_model(rounds, role, "1", "guard")
        # A blank model runs the reviewer's role row, so it is below only a row above that one.
        ran = named
        if want and not model:
            own = (role_model_table(pointer_checkout()) or {}).get(role)
            ran = role_model_rank(own) if own else None
        if want and ran is not None and ran < ROLE_MODEL_RANK.index(want):
            return "Reviewer round 1 on a guard or check change runs on %s. Spawn it with model %s." % (want.capitalize(), want)
    return ""


# THE ROLE MODEL ROW (rule agent-role-model, decision agent-model-cap). The model per role is read at each spawn from the
# pointer checkout's decision record, so the guard holds no copy of the table. A row names a role in its first cell and a
# model in its second; a first cell that holds anything but role words (a qualifier such as `reviewer, rounds 2 and 3`, a
# skill, a hook) names no role, and the first row for a role wins. Cost per Agent or Task spawn: one read of the record and,
# for a spawn with no model, one read of the agent files. No process starts and no file is written, except the one
# `agent-role-model-unread` log line when a read fails.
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
# A reviewer brief whose round has a round row above the reviewer's row (a `Round N of 3` marker, a guard marker line, a
# fix verifier brief) may run on that row's model: role_round_table reads the rows, and ROLE_ROUND_FALLBACK stands in for any row the
# record does not hold. A reviewer whose brief's first non-blank line starts with FIX_CHECK_MARKER (a fix verifier) runs its fix verifier row.
# An Explore may run Sonnet, above its Haiku row, only when its brief's first non-blank line carries
# EXPLORE_AUDIT_MARKER (decision agent-model-cap). Case-sensitive, so lowercase prose does not count. It counts on the first line, with anything ahead of it, as BRIEF_MARKERS says; marker_hits reads it.
from shared_names import EXPLORE_AUDIT_MARKER, FIX_CHECK_MARKER  # noqa: E402  the one home, shared with the spawn judge (hooks/call_judge.py)
from shared_names import REVIEW_GUARD_MARKER  # noqa: E402  the one home of the guard marker, beside the audit marker
EXPLORE_ROLE = "Explore"
ROLE_REVIEWER_FREE_ROUNDS = ("2", "3")  # the rounds of ROLE_ROUND_FALLBACK's reviewer rows, one home for the default
ROLE_MODEL_ENV = "CLAUDE_CODE_SUBAGENT_MODEL"
ROLE_WORKFLOW_MODEL_ENV = "CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL"  # the model a no-model Workflow agent() call is served
ROLE_MODEL_REASON = (
    "Rule (configuration): this spawn names a model above the one its role runs on. Remedy: drop the model "
    "field, or name the role's model%s. (decision agent-model-cap)"
)
# A reviewer has a second way past its row, so only its refusal names it. Rounds come from the constant at call time.
ROLE_REVIEWER_ROUND_REMEDY = ", or, when this brief is for review round %s, open its first line with a `Round N of 3` marker (%s)"
# Named only while the `1 guard` row sits above the reviewer's row: at the reviewer's own row the marker lifts nothing.
ROLE_REVIEWER_GUARD_REMEDY = ", or, when it is for a guard or check diff, start a line with `%s`"
ROLE_REVIEWER_FIX_CHECK_REMEDY = (", or, when this brief is a fix check, open its first line with the `%s` marker, "
                                  "or with `Round N of 3 (fix check)` (N = %s)")
# Last sentence of a reviewer's refusal. It says the first review runs on the role's model only while the first round has no row above the reviewer's row.
ROLE_REVIEWER_FIRST_ROUND_NOTE = "; review round 1 and the test-author run on their role's model"
ROLE_TEST_AUTHOR_NOTE = "; the test-author runs on its role's model"
# An Explore has a second way past its row, so only its refusal names it, and only for a ranked model: the marker
# does not lift a model the table does not rank.
ROLE_EXPLORE_AUDIT_REMEDY = ", or, when this brief is an audit, open its first line with the `%s` marker"
ROLE_NO_MODEL_MATCH = "no model, role "   # the matched text of the no-model refusal, which never_lifted reads
ROLE_NO_MODEL_REASON = (
    "Rule (configuration): this spawn names no model, its role has no model of its own, and no default "
    "model is set, so it would run on its parent's model. Remedy: name the role's model%s. "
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


def _role_rows(pointer_root):
    """[(role, model word, effort cell)] for each role of each role row of the record, in file order, or None when the
    record cannot be read. A row names roles in its first cell and a ranked model in its second; a row that names
    neither is left out. The effort cell is the third cell as written ("" when the row has none). The one parser of the
    role rows, shared by role_model_table and role_effort_table."""
    text = _role_record_text(pointer_root)
    if text is None:
        return None
    rows = []
    for line in text.splitlines():
        if not line.lstrip().startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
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


def role_effort_table(pointer_root):
    """{role: first word of its Effort cell, lowercase} for the roles of role_model_table, the first row for a role
    winning, or None when the record cannot be read or holds no row. A cell with no word gives "". The word may be no
    effort level (`model default`, `n/a`): EFFORT_LEVELS says which are."""
    table = {}
    for name, _, effort in _role_rows(pointer_root) or ():
        word = ROLE_FIRST_WORD.match(effort.replace("`", ""))
        table.setdefault(name, word.group(1).lower() if word else "")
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
    text = _role_record_text(pointer_root)
    if text is None:
        return None
    rows = []
    for line in text.splitlines():
        if not line.lstrip().startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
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
# model of each round: the key is (role, round, kind), the round a number or "fix verifier", the kind "guard" for a
# first-round brief with the guard marker and "other" for every other brief. role_round_table is the one reader; the merge tool
# reads it through the guard's helpers. A row the record lacks, or one whose model has no rank, falls back to
# ROLE_ROUND_FALLBACK (sonnet for a reviewer's `1 guard`, later rounds and fix verifier, no row for the builder's third try, which runs its role row, sonnet (owner item 893); no `1 other` entry). Cost: one more read of the record per spawn.
ROLE_ROUND_HEADER = ["role", "round", "model", "effort"]
ROLE_ROUND_CELL = re.compile(r"(\d+|fix verifier)(?:\s+(guard|other))?$")
ROLE_ROUND_FIX = "fix verifier"
ROLE_ROUND_EXACT = ("2",)  # the second round above its row is refused at the step-up, where no override lifts it; a later round above its row falls to the Opus ceiling
ROLE_ROUND_FALLBACK = dict([(("reviewer", n, "other"), "sonnet") for n in ROLE_REVIEWER_FREE_ROUNDS]
                           + [(("reviewer", "1", "guard"), "sonnet"), (("reviewer", ROLE_ROUND_FIX, "other"), "sonnet")])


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
    """[(role, round, kind, model word, row text)] for each row of the record's round table, the model word as written (lowercase,
    ranked or not), or None when the record cannot be read. A row whose Round cell is none of a number, `N guard`, `N other` or
    `fix verifier` names no round and is left out. Only the table under the round header is read: other four-cell tables are not."""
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
            rows.append((cells[0].lower(), cell.group(1), cell.group(2) or "other", word.group(1).lower(), line.strip()))
    return rows


def role_round_table(pointer_root):
    """{(role, round, kind): model word} of the record's round rows, the first row for a key winning, or None when the record
    cannot be read or holds no round row. The one reader of the round rows."""
    rows = role_round_rows(pointer_root)
    table = {}
    for role, n, kind, word, _ in rows or ():
        table.setdefault((role, n, kind), word)
    return table or None


def role_round_model(rounds, role, n, kind="other"):
    """The model word the round row (role, n, kind) names, from `rounds` (role_round_table's read, or None) and else from
    ROLE_ROUND_FALLBACK; None when neither holds a row. A record row whose model has no rank is skipped, as lint reports it."""
    word = (rounds or {}).get((role, n, kind))
    if word in ROLE_MODEL_RANK:
        return word
    return ROLE_ROUND_FALLBACK.get((role, n, kind))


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
# Opus-ceiling refusal for a role other than builder add BRIEF_LITERAL_REMEDY: no builder marker grants Opus, so a readable
# brief would not lift a builder's Opus refusal. The remedy stays lowercase mid-sentence, so both refusals carry the same words.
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
    BRIEF_LITERAL_REMEDY (but not a builder's Opus refusal), so the author can make the marker readable. A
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


def role_model_check(tool: str, tool_input, hold=None):
    """(reason, matched, unread) for the spawns of an Agent, Task or Workflow call against their roles' rows: the
    first refusal, else the first unread. `hold` is the session's live model hold (override.model_override), which
    replaces the row of the roles it covers with its model as the ceiling (role_hold_verdict). Cost: one table read per
    spawn."""
    unread = ("", "", False)
    for spawn in spawn_inputs(tool, tool_input, hold is not None):
        verdict = role_model_one(spawn, hold)
        if verdict[0]:
            reason, matched, unread_here = verdict
            return reason, matched, unread_here
        if verdict[2] and not unread[2]:
            unread = verdict
    return unread


def review_guard_marked(brief) -> bool:
    """True when a line of the brief starts with REVIEW_GUARD_MARKER after any leading spaces or tabs, case-sensitive, so mid-line text does not count.
    A line inside a ``` fence does not count: a quoted brief or example is not the brief's own marker.
    The marker ends at the end of the line, whitespace or a full stop: a pasted template line `yes|no`, `yesterday`
    or `yes-ish` is not a choice of yes."""
    if not isinstance(brief, str):
        return False
    fenced = False
    for line in brief.split("\n"):
        if line.strip().startswith("```"):
            fenced = not fenced
        elif not fenced and line.lstrip(" \t").startswith(REVIEW_GUARD_MARKER):
            if (line.lstrip(" \t")[len(REVIEW_GUARD_MARKER):] or " ")[0] in " \t\r.":
                return True
    return False


def reviewer_round_models(rounds, prompt):
    """The model words of the round rows a reviewer brief invokes: the `other` row of each `Round N of 3` marker, the `1 guard` row
    when the brief carries the guard marker (on any round), and the fix verifier row on a fix verifier brief. A row the table lacks
    gives no word, so a brief with no marker gives none."""
    words = [role_round_model(rounds, "reviewer", n) for kind, n in brief_markers(prompt) if kind.lower() == "round"]
    if review_guard_marked(prompt):
        words.append(role_round_model(rounds, "reviewer", "1", "guard"))
    if ("fixcheck", None) in marker_hits(prompt):
        words.append(role_round_model(rounds, "reviewer", ROLE_ROUND_FIX))
    return [word for word in words if word]


def reviewer_free_rounds(rounds, row):
    """The rounds whose `other` round row for a reviewer is above `row` (the reviewer's role-row model), in order: the rounds a
    `Round N of 3` marker lifts a reviewer. The first round is in it only when its `other` row is above the role's row."""
    rank = ROLE_MODEL_RANK.index(row)
    found = {n for role, n, kind in set(ROLE_ROUND_FALLBACK) | set(rounds or ())
             if role == "reviewer" and kind == "other" and n.isdigit()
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


def hold_exempt(spawn, role, rounds) -> bool:
    """True for a spawn the main rows already free from the row it runs under: a standing Opus role, an Explore on an audit
    brief, a reviewer whose brief names a later round, a fix check or the guard marker. A hold that names no role leaves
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


def role_model_one(tool_input, hold=None):
    """(reason, matched, unread) for one spawn against its role's row. `reason` is the deny, or "".
    `unread` is true when the table or the agent files could not be read: the spawn then passes. With no pointer checkout the rule stands down, silent. A spawn on Opus or Fable is left to
    opus_spawn_hit. An Explore on an audit brief
    (EXPLORE_AUDIT_MARKER), a reviewer on a later-round brief and a reviewer on a fix check brief
    (FIX_CHECK_MARKER) run above the row. Pure, so never_lifted may call it too.
    An above-row refusal is liftable by the general override (decision agent-model-cap); the
    no-model refusal (matched ROLE_NO_MODEL_MATCH...) is not, and never_lifted reads only that one.
    With `hold`, the owner's model hold is judged first (role_hold_verdict)."""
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
        if role == EXPLORE_ROLE and named < top and ("audit", None) in marker_hits(tool_input.get("prompt")):
            return "", "", False
        if role == "reviewer" and any(role_model_rank(word) >= named
                                      for word in reviewer_round_models(rounds, tool_input.get("prompt"))):
            return "", "", False
        if named > ROLE_MODEL_RANK.index(row):
            extra = ""
            if role == EXPLORE_ROLE and named < top:
                extra = ROLE_EXPLORE_AUDIT_REMEDY % EXPLORE_AUDIT_MARKER
            if role == "reviewer":
                free = reviewer_free_rounds(rounds, row)
                extra = ROLE_REVIEWER_ROUND_REMEDY % (" or ".join(free), ", ".join("`Round %s of 3`" % n for n in free))
                guard_row = role_round_model(rounds, role, "1", "guard")
                if guard_row and ROLE_MODEL_RANK.index(guard_row) > ROLE_MODEL_RANK.index(row):
                    extra += ROLE_REVIEWER_GUARD_REMEDY % REVIEW_GUARD_MARKER
                extra += ROLE_REVIEWER_FIX_CHECK_REMEDY % (FIX_CHECK_MARKER, " or ".join(free))  # glossary-ok: the line keeps its names; only the rounds came from the rows
            if tool_input.get(BRIEF_UNREAD):
                extra += ", or " + BRIEF_LITERAL_REMEDY
            if role == "reviewer":
                extra += ROLE_TEST_AUTHOR_NOTE if "1" in free else ROLE_REVIEWER_FIRST_ROUND_NOTE
            return ROLE_MODEL_REASON % extra, model, False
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


# THE EFFORT FILL (decision agent-model-cap, "The effort fill"). An allowed Agent or Task call that sets no effort gets its row's
# level. Cost per such spawn: at most three reads of the record; no process starts and no file is written.
AUDIT_EXPLORE_ROW_KEY = "explore that audits or judges meaning, not a plain search"  # judge_row_key of the audit Explore row


def marked_round_row(role, prompt):
    """The (role, round, kind) key of the round row a brief marks, or None. A reviewer's fix check is the fix verifier row;
    else the last `Round N of 3` marker names the round, and a reviewer brief with the guard marker alone names the first."""
    name = role_key(role)
    if name == "reviewer" and ("fixcheck", None) in marker_hits(prompt):
        return name, ROLE_ROUND_FIX, "other"
    marks = [number for marker, number in brief_markers(prompt) if marker.lower() == "round"]
    guard = name == "reviewer" and review_guard_marked(prompt)
    n = marks[-1] if marks else ("1" if guard else None)
    return None if n is None else (name, n, "guard" if n == "1" and guard else "other")


def spawn_effort(tool_input) -> str:
    """The effort level the model table gives this spawn, or "" when no row gives one. The marked round row wins; then the
    audit Explore row, for an Explore on an audit brief that names a model above Haiku; then the role row."""
    pointer = pointer_checkout()
    efforts = role_effort_table(pointer) if pointer else None
    if not efforts:
        return ""
    role = role_name(efforts, tool_input.get("subagent_type"))
    prompt = tool_input.get("prompt")
    marked, cell = marked_round_row(role, prompt), None
    if marked:
        for row_role, n, kind, _, line in role_round_rows(pointer) or ():
            cells = line.strip("|").split("|")
            if (row_role, n, kind) == marked and len(cells) > 3:
                cell = cells[3]
                break
    if cell is None and role == EXPLORE_ROLE and ("audit", None) in marker_hits(prompt) \
            and (role_model_rank(str(tool_input.get("model") or "")) or 0) > 0:
        cell = (judge_rows(pointer) or {}).get(AUDIT_EXPLORE_ROW_KEY, ("", None))[1] or ""
    if cell is None:
        cell = efforts.get(role, "")
    word = ROLE_FIRST_WORD.match(cell.replace("`", ""))
    level = word.group(1).lower() if word else ""
    return level if level in EFFORT_LEVELS else ""


def effort_fill(tool: str, tool_input):
    """The input of an Agent or Task call with `effort` set from its row, or None when the call sets its own effort, no row
    gives a level, or the call is no spawn. guard.py sends it as updatedInput, for an allowed call only."""
    if tool not in SPAWN_TOOLS or not isinstance(tool_input, dict) or tool_input.get("effort"):
        return None
    level = spawn_effort(tool_input)
    return dict(tool_input, effort=level) if level else None


OPUS_STANDING_ROLES = ("Plan", "designer", REFUTER_ROLE)
MODEL_SPAWN_HEAD = (
    "Rule (configuration): this spawn sets model %s, above its role's model. That model runs only on the owner's own "
    "typed words that name it for this spawn, or his `override`"
)
# Opus only: Plan, the designer and the refuter are Opus grants, and none covers Fable.
MODEL_SPAWN_STANDING = ", except Plan, the designer and the refuter"
MODEL_SPAWN_TAIL = (
    " (decision agent-model-cap). A step grant lifts the model its words name. Remedy: run this spawn on the role's "
    "model now, and do not ask the owner for the model. If he named a model for this work, say in your report that his "
    "word did not hold. A reviewer's Round 2 or Round 3 brief names sonnet. A builder's third try runs Sonnet."
)


def model_spawn_reason(model: str) -> str:
    """The agent-model-cap refusal for a spawn on `model` (Opus or Fable), built from the parts above so the two share one
    text. Only an Opus spawn names the standing grants; no standing grant lifts Fable."""
    standing = "" if "fable" in model.lower() else MODEL_SPAWN_STANDING
    return MODEL_SPAWN_HEAD % model + standing + MODEL_SPAWN_TAIL


WORKFLOW_TOOL = "Workflow"  # the script tool that starts agents; with SPAWN_TOOLS, the call names that spawn one (lint/report_guard.py reads it too)


def lift_passed_hit(tool: str, cwd: str) -> str:
    """The settings file whose cap lift is past its deadline, for an Agent, Task or Workflow spawn, else "". The reader is
    guard_model_cap's lift_past_deadline; a file it cannot read gives "" and leaves the call to config_watch's own sweep."""
    return lift_past_deadline(cwd) if tool in SPAWN_TOOLS or tool == WORKFLOW_TOOL else ""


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
    role, brief = tool_input.get("subagent_type"), tool_input.get("prompt")  # noqa: F841  the builder mutants of this clause read brief
    if role in OPUS_STANDING_ROLES:
        return False
    return True
