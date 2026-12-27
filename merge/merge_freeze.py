"""The freeze family of the merge tool (decision merge-split-by-family): the read of an old batch integration pull request's freeze block and the replaced names of a body.

merge/merge.py loads this file at its end, by path, as a new module for each copy of merge.py (`load_family`), so two copies of merge.py hold two copies of this code. It keeps each name here: `name = _fz.name`.
Each name that merge.py binds is read here as `_m.<name>` and never imported. `_m` is a view of that copy's own globals, set before this file runs. A patch of merge.<name> then reaches this code, and no copy reads another's names.
A name defined here is called here by its own name, so a test patches it as merge._fz.<name>; merge.py's own callers read the rebound merge.<name>.
This file never imports merge: under the guard the merge module is named merge_tool, so that import would load a second copy.
"""
_m = globals()["_m"]  # set by merge.py's load_family before this file runs; read as a global so that a static check sees it bound

# ------------------------------------------------------------------ read of an old batch integration PR
# An old batch integration PR keeps its lane set in its body, between two marker lines. parse_freeze reads that block, so the lane lint
# can tell such a PR from a lane PR (is_integration_pr). Nothing here builds or drops a batch.

BATCH_BEGIN, BATCH_END = "<!-- batch-freeze:begin -->", "<!-- batch-freeze:end -->"
from shared_names import BATCH_PREFIX  # noqa: E402  hooks/shared_names.py, the one home; merge.py puts hooks on sys.path before it loads this file

def integration_branch(name):
    """The one home of the integration branch form: batch NAME is on `batch-NAME`."""
    return f"{BATCH_PREFIX}{name}"

def is_integration_pr(info):
    """True when PR `info` (its "branch" and "body") is a batch integration PR: its body holds a freeze block and its branch is the integration branch
    of that block's batch name. A body parse_freeze cannot read, or a body that is None (unread), is not one: the PR is read as a lane PR, so an unread body never skips a draft run."""
    if info.get("body") is None:
        return False
    try:
        block = parse_freeze(info["body"])
    except _m.Stop:
        return False
    return bool(block) and info["branch"] == integration_branch(block["name"])

def freeze_markers(lines):
    """-> (begin indexes, end indexes): the marker lines outside a fenced code block, which is an example and not a block.
    A body edited on the web has CRLF line ends: the comparison ignores the CR."""
    begins, ends, fence = [], [], None
    for i, line in enumerate(lines):
        line = line.rstrip("\r")
        m = _m.re.match(r" {0,3}(`{3,}|~{3,})", line)
        if fence:
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence) and not line.strip().strip(fence[0]):
                fence = None
        elif m:
            fence = m.group(1)
        elif line == BATCH_BEGIN:
            begins.append(i)
        elif line == BATCH_END:
            ends.append(i)
    return begins, ends

def parse_freeze(body):
    """-> None when the body holds no block, else {name, on: (branch, sha) or None, base: sha or None, lanes: {PR: head}, dropped: [PR], marked: True when the block holds a
    `Dropped:` line, `Dropped: none` too (a block with none is old data: its drops were never written),
    blamed: [PR] (the lanes the last FAILing lint of the batch head blamed), linted: sha or None (the head a lint and the ready checks passed), at: (begin line, end line)}.
    A body with more or fewer than one begin and one end marker, or a line in the block this tool cannot read, is a Stop."""
    lines = body.split("\n")
    begins, ends = freeze_markers(lines)
    if not begins and not ends:
        return None
    if len(begins) != 1 or len(ends) != 1 or ends[0] < begins[0]:
        raise _m.Stop(f"the pull request body holds {len(begins)} begin and {len(ends)} end marker lines outside a code block, not one pair. Fix the body by hand. {_m.FREEZE_CITE}")
    block = {"name": None, "on": None, "base": None, "lanes": {}, "dropped": [], "marked": False, "blamed": [], "linted": None, "at": (begins[0], ends[0])}
    for line in (x.rstrip("\r") for x in lines[begins[0] + 1:ends[0]]):
        if not line.strip():
            continue
        if m := _m.re.fullmatch(r"Batch: ([a-z0-9-]{1,32})", line):
            block["name"] = m.group(1)
        elif m := _m.re.fullmatch(r"On: (\S+) ([0-9a-f]{40})", line):
            block["on"] = m.group(1, 2)
        elif m := _m.re.fullmatch(r"Base: ([0-9a-f]{40})", line):
            block["base"] = m.group(1)
        elif m := _m.re.fullmatch(r"Lane: #(\d+) ([0-9a-f]{40})", line):
            if int(m.group(1)) in block["lanes"]:
                raise _m.Stop(f"the frozen block lists #{m.group(1)} twice. Fix the body by hand. {_m.FREEZE_CITE}")
            block["lanes"][int(m.group(1))] = m.group(2)
        elif m := _m.re.fullmatch(r"Dropped: (?:#(\d+)|none)", line):
            block["marked"] = True
            if m.group(1):
                block["dropped"].append(int(m.group(1)))
        elif m := _m.re.fullmatch(r"Blamed: #(\d+)", line):
            block["blamed"].append(int(m.group(1)))
        elif m := _m.re.fullmatch(r"Linted: ([0-9a-f]{40})", line):
            block["linted"] = m.group(1)
        else:
            raise _m.Stop(f"the frozen block has a line this tool cannot read: {line!r}. Fix the body by hand. {_m.FREEZE_CITE}")
    if block["name"] is None or not block["lanes"]:
        raise _m.Stop(f"the frozen block names no batch or no lane. Fix the body by hand. {_m.FREEZE_CITE}")
    return block

def freeze_lines(name, lanes, dropped=(), on=None, base=None, blamed=(), linted=None):
    """-> the block's lines, markers included. `lanes` is {PR: head}, listed by PR number; `on` is (branch, sha) or None; `base` is the sha
    of the base branch the batch was built on, or None (a block made before Base was recorded). `blamed` is the lanes the last FAILing lint of the
    batch head blamed, the only lanes a drop may take off after the build. `linted` is the head a lint and the ready checks passed, or None: a
    rebuild leaves it None, because the new head is no head a lint read. The block always holds a `Dropped:` line: `Dropped: none` when `dropped` is empty, so a block
    with no such line reads as old data (combine_train.read_measures)."""
    return [BATCH_BEGIN, f"Batch: {name}", *([f"On: {on[0]} {on[1]}"] if on else []), *([f"Base: {base}"] if base else []),
            *(f"Lane: #{n} {lanes[n]}" for n in sorted(lanes)),
            *([f"Dropped: #{n}" for n in dropped] or ["Dropped: none"]), *(f"Blamed: #{n}" for n in sorted(blamed)), *([f"Linted: {linted}"] if linted else []), BATCH_END]

NAMED_REPLACED_LINE = _m.re.compile(r"^[ \t]*(?:[-*+][ \t]+)?\**(?:Replaces|Carries)\**:?\**[ \t]+(?:PR[ \t]+)?(#\d+(?:(?:[ \t]*,[ \t]*(?:and[ \t]+|&[ \t]*)?|[ \t]+and[ \t]+|[ \t]*&[ \t]*)(?:PR[ \t]+)?#\d+)*)(?=\**[ \t]*(?:$|[.!?;](?:[ \t]|$)))", _m.re.I)

def replaced_names(info, n):
    """-> the numbers of the pull requests that the body of pull request `n` (`info`: its "branch" and "body") names as replaced, in order, once each.
    A line that starts `Replaces #N` or `Carries #N` names them (`PR #N`, a colon and bold marks may stand between; a list like `#1, #2, and #3` may follow), outside a fenced block, a quote line and a code span, so an example
    names none. The number list counts only when the line or its sentence ends right after it (`Replaces #1 in the docs`, `Replaces #12's polling`
    and `Carries #5 forward` name nothing). A batch integration PR never names a lane its freeze block has dropped, not even from a `Replaces` or `Carries` line. The PR itself and a reference to another repo (`org/repo#N`, a URL) are never named; `see #N` and `related #N`
    start no line of either form. The lanes of a batch integration PR's freeze block are not named: they close after it merges (members_of, close_members_after_merge)."""
    rows = info["body"].replace("\r\n", "\n").split("\n")
    fenced = _m.stale_cites.fenced_lines(rows)
    names = []
    for number, row in enumerate(rows, 1):
        if number in fenced or _m.stale_cites.HEADING_OR_QUOTE.match(row):
            continue
        m = NAMED_REPLACED_LINE.match(_m.stale_cites.CODE_SPAN.sub("", row))
        names += [int(x) for x in _m.re.findall(r"#(\d+)", m.group(1))] if m else []
    dropped = parse_freeze(info["body"])["dropped"] if is_integration_pr(info) else ()
    return [x for x in dict.fromkeys(names) if x != n and x not in dropped]
