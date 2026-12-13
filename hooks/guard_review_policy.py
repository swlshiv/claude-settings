"""The guard's review-policy family: the readers of the role record's effort, review and role-list rows.

guard.py is the only entry point. The family holds the effort words (`EFFORT_LEVELS`), the record-branch reader
(`record_branch_of`), the role effort table (`role_effort_table`), the review rows and their one reader
(`review_policy_table`, `review_policy`, `review_policy_drift`, with `REVIEW_POLICY_*`), and the lint-time drift
readers (`role_round_drift`, `role_list_drift`, with `ROLE_BUILTINS`). The merge tool and lint read them through
`guard`. The rule index stays in guard.py's header.
"""
# INSTALL_ID = "uninstalled"

import re

from guard_agent_spawn import (
    EFFORT_LEVELS,  # noqa: F401  read as guard.EFFORT_LEVELS by lint/check_agent_models.py (pin_effort_problem); its home is guard_agent_spawn
    EXPLORE_ROLE, OPUS_STANDING_ROLES, ROLE_DEFAULT, ROLE_FIRST_WORD, ROLE_MODEL_RANK, _role_record_text, _role_rows,
    role_agent_keys, role_model_table, role_round_rows,
)
from guard_core import layout_module as _layout_module
from guard_merge import DEFAULT_RECORD_BRANCH
from guard_rule9 import HAIKU_ROLES


def record_branch_of(root):
    """The record branch of the checkout at `root`: lint/layout.py record_branch, else "roadmap" when the
    layout cannot be read."""
    try:
        layout = _layout_module()
        return layout.record_branch(root)
    except Exception:
        return DEFAULT_RECORD_BRANCH


def role_effort_table(pointer_root):
    """{role: first word of its Effort cell, lowercase} for the roles of role_model_table, the first row for a role
    winning, or None when the record cannot be read or holds no row. A cell with no word gives "". The word may be no
    effort level (`model default`, `n/a`): EFFORT_LEVELS says which are."""
    table = {}
    for name, _, effort in _role_rows(pointer_root) or ():
        word = ROLE_FIRST_WORD.match(effort.replace("`", ""))
        table.setdefault(name, word.group(1).lower() if word else "")
    return table or None


# THE REVIEW ROWS (decision agent-model-cap, "The round rows", second table). A table under the header `Kind | Guard or check |
# Rounds owed after a pass | Last round | Net value owed after a failed last round` gives each change's review policy: the key is
# (kind, guard), the value (owed, last, net): the round a pass must reach to end the review, the final round, and whether a failed
# final round still owes its net value. review_policy_table is the one reader; the merge tool and lint read it through the guard.
# A row the record lacks or cannot read falls back to REVIEW_POLICY_FALLBACK, which equals the shipped rows.
REVIEW_POLICY_HEADER = ["kind", "guard or check", "rounds owed after a pass", "last round", "net value owed after a failed last round"]
REVIEW_POLICY_KINDS = ("normal", "delete-only", "docs-only")
REVIEW_POLICY_CAP = 3  # rule roles-review-cap-three: no row names a last round above this
REVIEW_POLICY_FALLBACK = {("normal", "no"): (1, 3, False), ("normal", "yes"): (1, 3, True),
                          ("delete-only", "no"): (1, 1, False), ("delete-only", "yes"): (1, 3, True),
                          ("docs-only", "no"): (0, 3, False)}  # docs-only has no yes row: it touches no guard or check


def review_policy_rows(pointer_root):
    """[(cells, row text)] for each row of the record's review rows table, the cells as written (lowercase, backticks dropped), or
    None when the record cannot be read. Only the table under the review header is read; its separator line is left out."""
    text = _role_record_text(pointer_root)
    if text is None:
        return None
    rows, inside = [], False
    for line in text.splitlines():
        if not line.lstrip().startswith("|"):
            inside = False
            continue
        cells = [cell.strip().replace("`", "").lower() for cell in line.strip().strip("|").split("|")]
        if cells == REVIEW_POLICY_HEADER:
            inside = True
        elif inside and not all(re.fullmatch(r":?-+:?", cell) for cell in cells):
            rows.append((cells, line.strip()))
    return rows


def review_policy_row(cells):
    """((kind, guard), (owed, last, net)) of one review row's cells, or None when the row is malformed: not five cells, a kind outside
    REVIEW_POLICY_KINDS, a guard word other than yes or no, a round cell that is not a number, a last round outside 1..REVIEW_POLICY_CAP,
    owed above last, or a net word other than yes or no, or a docs-only row with Guard or check yes (a docs-only change has none)."""
    if len(cells) != len(REVIEW_POLICY_HEADER):
        return None
    kind, guard, owed, last, net = cells
    if kind not in REVIEW_POLICY_KINDS or guard not in ("yes", "no") or net not in ("yes", "no"):
        return None
    if kind == "docs-only" and guard == "yes":
        return None
    if not (re.fullmatch(r"\d+", owed, re.ASCII) and re.fullmatch(r"\d+", last, re.ASCII)):
        return None
    if not 1 <= int(last) <= REVIEW_POLICY_CAP or int(owed) > int(last):
        return None
    return (kind, guard), (int(owed), int(last), net == "yes")


def review_policy_table(pointer_root):
    """{(kind, guard): (owed, last, net)} of the record's well-formed review rows, the first row for a key winning, or None when the
    record cannot be read or holds no well-formed row. The one reader of the review rows."""
    table = {}
    for cells, _ in review_policy_rows(pointer_root) or ():
        row = review_policy_row(cells)
        if row:
            table.setdefault(*row)
    return table or None


def review_policy(rows, kind, guard):
    """(owed, last, net) for a change of this kind and Guard or check: its row in `rows` (review_policy_table's read, or None), else
    REVIEW_POLICY_FALLBACK."""
    return (rows or {}).get((kind, guard)) or REVIEW_POLICY_FALLBACK[(kind, guard)]


def review_policy_drift(pointer_root):
    """One line per problem in the review rows, [] when none or when the record cannot be read (the lint check reports that as unknown):
    a malformed row, a (kind, guard) key that two well-formed rows hold (the first wins, so the second is dead), and a record that holds no
    review row at all (a missing table, a renamed header or a header with no row), where the guard runs on REVIEW_POLICY_FALLBACK.
    Lint-time only, like role_round_drift."""
    rows = review_policy_rows(pointer_root)
    if rows is None:
        return []
    if not rows:
        return ["the record holds no review row (a missing table, a header other than `%s`, or a header with no row), so the guard runs on "
                "its built-in fallback" % " | ".join(REVIEW_POLICY_HEADER)]
    lines, seen = [], set()
    for cells, text in rows:
        row = review_policy_row(cells)
        if row is None:
            lines.append("review row is malformed (a kind of %s, a Guard or check of yes or no, docs-only with Guard or check no, whole-number "
                         "round cells with a last round of 1 to %d and no more owed than last, and a net value of yes or no): %s"
                         % (", ".join(REVIEW_POLICY_KINDS), REVIEW_POLICY_CAP, text))
        elif row[0] in seen:
            lines.append("review row repeats the key %s, Guard or check %s, which an earlier row holds: %s" % (row[0] + (text,)))
        else:
            seen.add(row[0])
    return lines


def role_round_drift(pointer_root):
    """One line per round row whose model the guard cannot rank, [] when none or when the record cannot be read (the lint check
    reports that as unknown). Lint-time only, like role_list_drift."""
    return ["round row names a model the guard cannot rank (%r): %s" % (word, text)
            for _, _, _, word, text in role_round_rows(pointer_root) or () if word not in ROLE_MODEL_RANK]


# General-purpose and claude have no agents/ file, so they are listed here to count as real roles. Plan and Explore
# have agents/ files and are listed too, so the check does not depend on those files.
ROLE_BUILTINS = (ROLE_DEFAULT, "claude", "Plan", EXPLORE_ROLE)


def role_list_drift(pointer_root):
    """One line per disagreement between the role table and the three role lists, [] when all agree or when the
    table or the agents folder cannot be read (the lint check reports that as unknown). Lint-time only. Cost per
    lint run: each agent file is read 3 times and the table twice. main() in lint/check_agent_models.py reads each
    file once (frontmatter() parses that text), role_list_problems reads the table and the files once to test
    readability, and this function reads both again. floor_hit, opus_spawn_hit and hooks/override.py keep their constants.
    A real role has an agents/ file `name` or is built in, which drops the table's non-role keys."""
    table = role_model_table(pointer_root)
    if table is None:
        return []
    try:
        agents = list(role_agent_keys(pointer_root))
    except OSError:
        return []
    import override
    real = {keys["name"] for keys in agents if keys.get("name")} | set(ROLE_BUILTINS)
    on = {word: {role for role, model in table.items() if model == word and role in real} for word in ROLE_MODEL_RANK}
    standing_want = on["opus"]
    # An Explore on Opus without the marker is lifted by a held Opus for explorers or by `override` (item 137 pick a, option b not picked).
    override_want = {role for role in table if role in real} - on["opus"] - {EXPLORE_ROLE}
    lists = (("HAIKU_ROLES", "hooks/guard.py", set(HAIKU_ROLES), on["haiku"], "a haiku row"),
             ("OPUS_STANDING_ROLES", "hooks/guard.py", set(OPUS_STANDING_ROLES), standing_want, "an opus row"),
             ("OPUS_ROLES", "hooks/override.py", set(override.OPUS_ROLES), override_want, "a row below opus"))
    lines = []
    for name, home, have, want, row in lists:
        for role in sorted(have - want):
            lines.append("%s lists %s, but the role table does not put it on %s (%s)" % (name, role, row, home))
        for role in sorted(want - have):
            lines.append("%s lacks %s, which the role table puts on %s (%s)" % (name, role, row, home))
    return lines
