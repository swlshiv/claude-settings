#!/usr/bin/env python3
"""The weekly test spot check: pack every test added or edited since a commit, and score the agents' answers.

    python3 lint/spot_check_pack.py --since COMMIT --out DIR [--key KEYDIR] [--head REV]
    python3 lint/spot_check_pack.py --score KEYDIR --answers ANSWERS [--retry RETRY] [--last-run FILE]

Pack mode ranks every test added or edited since COMMIT against every test in the tree at --head (default HEAD), old and
new, by shared words, and writes DIR/pack-NN.md, and KEYDIR/key.json in another folder. Each target is packed with its 5 nearest, so a repeat
from another pull request, or an old twin, sits beside it. The rank is never cut by a likeness: the agent reads the nearest
5 whatever their score. A pack holds about PACK_TOKENS tokens. Each pack also holds a few planted pairs from
lint/spot_check_labelled.json under neutral ids, each in the frame of a real target of the pack (render_pack; the measure is
lint/spot_check_frame_measure.py); the answers to them go in KEYDIR/key.json, never in a pack. Give an agent one
pack file only. It replies with one JSON object, {"repeats": [["T001", "T004"], ...]}, in the form the pack header asks for.

Pack mode refuses, with `unknown:` and exit 2, a --since that is no ancestor of --head, and a --since equal to --head: a
checkout whose origin/main is old reads an empty week, and a week with no range was not read. Run `git fetch origin main` first.

Score mode reads one answer file per pack (ANSWERS/pack-NN.json), scores each against KEYDIR/key.json, and writes the last-run
file that the roadmap build's upkeep row "test spot check" reads (skills/roadmap/build.py spot_check_summary). Its last line, the
last-run file and the row say how many packs held no plant (pack_tally): "35 packs, 34 checked, 1 not checked". A pack that
missed a planted repeat, or named a planted look-alike, is read once more: pass the second read's answers as --retry. It never
loops: a pack still missing a plant, or still naming a look-alike, is untrusted. The last-run file is written to --last-run
(default KEYDIR/last-run.json, so it lands the same from any checkout); triage copies it to roadmap/data/meta/test-spot-check.json
on the record branch. This script never commits it.

What it reads. Python tests go by the `ast` parser: a `test*` function in a class or at module level (also under an `if`,
`try`, `with`, `match`, `for` or `while` block), a module-level `case_*` function, and, in tests/guard/, each top-level call or
compound statement (one guard case row). Test paths are `hooks/guard_paths.is_test_rel`, the one home of that predicate. Any
other text file on a test path that changed (JS, shell, PowerShell, Go, JSON, Markdown, or a Python file the parser cannot
split) has no case splitter: the lines added since COMMIT go in raw, with no old twins, and the run prints which files. A file
that stays out is named with its reason: it is binary, or it has no added line.

The answers go in a key folder apart from the packs (--key, default OUT-key): only --score takes that path, and no agent is
given it. The run prints both paths.

Exit codes: 0 done; 1 (score only) some pack not trusted, last-run file still written; 2 unknown: a commit, plant, key or answer it
cannot read (an answer file that is not UTF-8 included), or, in pack mode, a packs or key folder that already holds an earlier
run. An unknown read prints `unknown: <why>` and writes no file.

Cost: git processes (a handful, plus one diff per raw file) and file reads, once per run, by the person or agent who runs it.
It adds no timer, log or long-lived process.
"""
import argparse
import ast
import datetime
import json
import math
import os
import re
import sys
import textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "hooks"))
import _nowindow  # noqa: E402  the one home of a no-window child start (hooks/_nowindow.py)
PLANTS_FILE = "lint/spot_check_labelled.json"
LAST_RUN_FILE = "last-run.json"  # in the key folder
# The fields of the last-run file, in the order spot_check_summary (skills/roadmap/build.py) reads them. Score mode writes
# the file from this tuple and that reader takes its keys from it, so the two cannot drift.
LAST_RUN_FIELDS = ("time", "packs", "commit", "since", "packCount", "notChecked")

# About 25,000 tokens a pack. Reason: one Sonnet agent reads one pack, and the median past Sonnet run in this repo ended at
# about 145k tokens of context (plan spot-check-plan, P5), so a pack is about a sixth of that and leaves room for the
# agent's reasoning and its answer. That an agent finds planted repeats at this size is unmeasured: the plants measure it.
PACK_TOKENS = 25000  # time-pinned-ok: only how the repeats read is cut into packs; it stops and refuses no run
# A raw chunk is a quarter of a pack at most, so a raw file never fills a pack alone and the chunks pack with tests.
RAW_CHUNK_TOKENS = PACK_TOKENS // 4
NEAREST = 5  # the brief: each target is packed with its 5 nearest
COMMON_SHARE = 0.10  # a word in this share of the cases or more counts toward no match (it names the suite, not the case)
CHARS_PER_TOKEN = 4  # time-pinned-ok: only sizes a pack and the printed estimate, never a limit; the plan's own estimate (bytes / 4), an assumption

GUARD_ROWS_DIR = "tests/guard/"
COMPOUND = (ast.For, ast.AsyncFor, ast.While, ast.If, ast.With, ast.AsyncWith, ast.Try) + (
    (ast.TryStar,) if hasattr(ast, "TryStar") else ()) + ((ast.Match,) if hasattr(ast, "Match") else ())

QUESTION = """\
You are reading tests for repeats. Below, each target test is shown with its nearest tests by shared words. A target marked
[new] or [edited] was added or changed this week; [old] was already in the suite.

"group Gnn" names the file and class a test sits in: tests with the same Gnn sit in one class. "(shown above)" means the body
of that test was printed earlier in this pack under the same id: read it there.

Two tests are a REPEAT when no change to the code can be named that fails one and passes the other. Tests that only look
alike are not repeats: rows that each guard one item of a list, or cases whose inputs differ in a way that a change to the
code could tell apart. Read the bodies, not the names. Name a pair only when at least one of its two is [new], [edited] or
[raw]: a pair of two [old] tests is not asked for. A pair named that is not a repeat counts against this pack, so name only
pairs you would defend.

Reply with one JSON object and nothing after it:
  {"repeats": [["T001", "T004"], ["T007", "T012"]], "notes": "one line per pair: what both check"}
Each pair names two ids from this pack, either order. Both bodies must be in this pack. Give an empty list
when you find none. Read test files only through this pack. Raw items hold the added lines of a test file that has no case
splitter (any language), with no old twins: a repeat there is two items of one pack, or a raw item and a test.
"""


class Unknown(Exception):
    """A read that could not run: reported as `unknown: <why>`, exit 2, never as clear."""


# ---- git ------------------------------------------------------------------------------------------------------------

def git(repo, *args, check=True):
    run = _nowindow.run(["git", "-C", repo] + list(args), capture_output=True)
    if run.returncode != 0 and check:
        raise Unknown("git %s failed: %s" % (" ".join(args[:2]), run.stderr.decode("utf-8", "replace").strip()[:200]))
    return run.stdout.decode("utf-8", "replace") if run.returncode == 0 else None


def commit_of(repo, rev):
    out = git(repo, "rev-parse", "--verify", "--quiet", rev + "^{commit}", check=False)
    if not out or not out.strip():
        raise Unknown("the commit %s cannot be read (a shallow checkout may lack it)" % rev)
    return out.strip()


def require_range(repo, since, head):
    """Refuse a range that is not a week read: an empty one (since is head), or one whose since is no ancestor of head. A checkout
    whose origin/main is old reads an empty week, and would turn the row green for seven days, or, with a since from the
    future of that head, move the judged commit back."""
    if since == head:
        raise Unknown("--since and --head are the same commit %s: an empty range reads no week of tests; if origin/main is "
                      "old, run `git fetch origin main`" % since[:10])
    run = _nowindow.run(["git", "-C", repo, "merge-base", "--is-ancestor", since, head], capture_output=True)
    if run.returncode == 1:
        raise Unknown("--since %s is no ancestor of --head %s: run `git fetch origin main`, or give a --since on the history "
                      "of --head" % (since[:10], head[:10]))
    if run.returncode != 0:
        raise Unknown("git merge-base failed: %s" % run.stderr.decode("utf-8", "replace").strip()[:200])


def pack_tally(count, not_checked):
    """The one line that says how many packs held a planted pair, and so were checked. The roadmap build's row prints it
    too (skills/roadmap/build.py spot_check_summary)."""
    return "%d packs, %d checked, %d not checked" % (count, count - not_checked, not_checked)


def blobs(repo, rev, paths):
    """{path: text or None} for each path at rev, through one `git cat-file --batch`. None when the path is not there."""
    request = "".join("%s:%s\n" % (rev, p) for p in paths).encode("utf-8")
    run = _nowindow.run(["git", "-C", repo, "cat-file", "--batch"], input=request, capture_output=True)
    if run.returncode != 0:
        raise Unknown("git cat-file failed: %s" % run.stderr.decode("utf-8", "replace").strip()[:200])
    data, at, found = run.stdout, 0, {}
    for path in paths:
        end = data.index(b"\n", at)
        head = data[at:end].split()
        at = end + 1
        if len(head) == 3 and head[1] == b"blob":
            size = int(head[2])
            found[path] = data[at:at + size].decode("utf-8", "replace")
            at += size + 1
        else:
            found[path] = None
    return found


def guard_paths_module():
    sys.path.insert(0, os.path.join(HERE, "..", "hooks"))
    try:
        import guard_paths
    except Exception as err:  # the hook layer may not import in a bare checkout
        raise Unknown("hooks/guard_paths.py cannot be loaded (%s)" % err)
    return guard_paths


# ---- cases ----------------------------------------------------------------------------------------------------------

def case_name(node):
    """The label of a guard case row: its first string argument, else the line."""
    call = node.value if isinstance(node, ast.Expr) else None
    if isinstance(call, ast.Call):
        for arg in call.args[:1]:
            if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                return arg.value[:90]
    return "row@%d" % node.lineno


def py_units(path, text):
    """[{path, group, name, line, text}] for each case in a Python test file, by the parser. Raises SyntaxError."""
    tree = ast.parse(text)
    lines = text.splitlines()

    def unit(node, group, name):
        first = min([node.lineno] + [d.lineno for d in getattr(node, "decorator_list", [])])
        body = textwrap.dedent("\n".join(lines[first - 1:node.end_lineno]))
        return {"path": path, "group": group, "name": name, "line": first, "text": body}

    found = []
    if path.startswith(GUARD_ROWS_DIR):
        for node in tree.body:
            if (isinstance(node, ast.Expr) and isinstance(node.value, ast.Call)) or isinstance(node, COMPOUND):
                found.append(unit(node, "rows", case_name(node)))
        return found

    def walk(body, group):
        for node in body:
            if isinstance(node, ast.ClassDef):
                walk(node.body, (group + "." if group else "") + node.name)
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if node.name.startswith("test") or (not group and node.name.startswith("case_")):
                    found.append(unit(node, group, node.name))
            elif isinstance(node, COMPOUND):  # a case under `if`, `try`, `with`, a loop is still a case of its class
                for part in ("body", "orelse", "finalbody"):
                    walk(getattr(node, part, []), group)
                for sub in getattr(node, "handlers", []) + getattr(node, "cases", []):  # `except` and `case` arms
                    walk(sub.body, group)

    walk(tree.body, "")
    seen = {}
    for u in found:  # a repeated label in one file must still be one key per case
        key = (u["group"], u["name"])
        seen[key] = seen.get(key, 0) + 1
        if seen[key] > 1:
            u["name"] = "%s#%d" % (u["name"], seen[key])
    return found


def key_of(u):
    return (u["path"], u["group"], u["name"])


def label(u):
    group = u["group"] + "." if u["group"] and u["group"] != "rows" else ""
    return "%s::%s%s (line %d)" % (u["path"], group, u["name"], u["line"])


# ---- ranking --------------------------------------------------------------------------------------------------------

WORD = re.compile(r"[A-Za-z]+")
CAMEL = re.compile(r"([a-z])([A-Z])")


def words(text):
    return [w.lower() for w in WORD.findall(CAMEL.sub(r"\1 \2", text)) if len(w) > 1]


class Index(object):
    """TF-IDF cosine over the words and adjacent word pairs of each case's name and body, words in COMMON_SHARE of the cases
    or more left out (measured by the coordinator on 30 known folds: 28 land in the top 5). Rank only: no likeness cutoff."""

    def __init__(self, units):
        self.units = units
        seqs = [words(u["name"] + "\n" + u["text"]) for u in units]
        df = {}
        for seq in seqs:
            for w in set(seq):
                df[w] = df.get(w, 0) + 1
        common = set(w for w, n in df.items() if n >= COMMON_SHARE * len(units))
        feats = []
        for seq in seqs:
            kept = [w for w in seq if w not in common]
            tf = {}
            for f in kept + [a + " " + b for a, b in zip(kept, kept[1:])]:
                tf[f] = tf.get(f, 0) + 1
            feats.append(tf)
        fdf = {}
        for tf in feats:
            for f in tf:
                fdf[f] = fdf.get(f, 0) + 1
        self.vectors, self.postings = [], {}
        for i, tf in enumerate(feats):
            vec = {f: (1 + math.log(n)) * math.log(len(units) / fdf[f]) for f, n in tf.items()}
            norm = math.sqrt(sum(x * x for x in vec.values())) or 1.0
            vec = {f: x / norm for f, x in vec.items()}
            self.vectors.append(vec)
            for f, x in vec.items():
                self.postings.setdefault(f, []).append((i, x))

    def nearest(self, i, count):
        """[(index, score)], the `count` units most alike unit i, best first, never i itself. Ties break by position."""
        score = {}
        for f, x in self.vectors[i].items():
            for j, y in self.postings[f]:
                if j != i:
                    score[j] = score.get(j, 0.0) + x * y
        return sorted(score.items(), key=lambda kv: (-kv[1], kv[0]))[:count]


def corpus(repo, rev, paths_mod):
    """(units, unsplit) over every Python test file at rev. unsplit is [(path, why)] for files the parser could not split."""
    names = git(repo, "ls-tree", "-r", "--name-only", rev).splitlines()
    tests = [n for n in names if n.endswith(".py") and paths_mod.is_test_rel(n)]
    texts = blobs(repo, rev, tests)
    units, unsplit = [], []
    for n in tests:
        try:
            got = py_units(n, texts[n] or "")
        except (SyntaxError, ValueError) as err:
            unsplit.append((n, "the parser cannot read it (%s)" % err))
            continue
        units.extend(got)
    return units, unsplit


# ---- what changed ---------------------------------------------------------------------------------------------------

def changed_test_files(repo, since, head, paths_mod):
    """[(status, old path, new path)] for each test-path file added, copied, modified or renamed since `since`."""
    out = git(repo, "diff", "--name-status", "-M", "-z", "--diff-filter=ACMR", since, head)
    parts = out.split("\0")
    found, at = [], 0
    while at < len(parts) and parts[at]:
        status = parts[at]
        if status[0] in "RC":
            old, new, at = parts[at + 1], parts[at + 2], at + 3
        else:
            old = new = parts[at + 1]
            at += 2
        if paths_mod.is_test_rel(new):
            found.append((status[0], old, new))
    return found


def added_lines(repo, since, head, old, new):
    """(lines added to the file since `since`, why there are none or None). Only a line inside a hunk counts, so an added
    line that itself starts with "++" is kept; the "+++ b/path" header sits before the first hunk."""
    out = git(repo, "diff", "-U0", "--no-color", "-M", since, head, "--", old, new)
    lines, in_hunk = [], False
    for line in out.split("\n"):
        if line.startswith("Binary files "):
            return [], "a binary file"
        if line.startswith("diff --git "):
            in_hunk = False
        elif line.startswith("@@"):
            in_hunk = True
        elif in_hunk and line.startswith("+"):
            lines.append(line[1:])
    if not lines:
        return [], "no line was added (a deletion, a mode change or an empty file)"
    return lines, None


def targets_of(repo, since, head, files, units_at_head, unsplit):
    """(targets, raw, notes, left_out): the units added or edited since `since` (each with a `status`), the raw items for
    every changed test-path text file with no case splitter, the lines that say what was read, and [(path, why)] for each
    file left out. `unsplit` is [(path, why)] for the Python files the parser could not read: each changed one goes in raw
    here, once, with the parser's reason."""
    notes, targets, raw, left_out = [], [], [], []
    by_path = {}
    for u in units_at_head:
        by_path.setdefault(u["path"], []).append(u)
    py = [f for f in files if f[2].endswith(".py")]
    base = blobs(repo, since, sorted(set(f[1] for f in py))) if py else {}
    for status, old, new in files:
        if new.endswith(".py") and new in by_path:
            base_units = None
            if status != "A" and base.get(old) is not None:
                try:
                    base_units = dict((key_of(u), u) for u in py_units(old, base[old]))
                except (SyntaxError, ValueError):
                    notes.append("%s: the file at %s cannot be parsed, so each of its cases counts as added" % (new, since[:10]))
            for u in by_path[new]:
                was = None if base_units is None else base_units.get((new, u["group"], u["name"]),
                                                                    base_units.get((old, u["group"], u["name"])))
                if was is None:
                    targets.append(dict(u, status="new"))
                elif was["text"] != u["text"]:
                    targets.append(dict(u, status="edited"))
            continue
        why = dict(unsplit).get(new) or ("no case splitter for %s files" % (os.path.splitext(new)[1] or "this kind of")
                                         if not new.endswith(".py") else "the file yields no case the parser can split")
        added, left = added_lines(repo, since, head, old, new)
        if added:
            raw.append({"path": new, "why": why, "lines": added})
        else:
            left_out.append((new, left))
    return targets, raw, notes, left_out


# ---- plants ---------------------------------------------------------------------------------------------------------

def load_plants(repo):
    path = os.path.join(repo, PLANTS_FILE)
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        per = data["perPack"]
        plants = data["plants"]
        want = {"repeat": int(per["repeat"]), "look-alike": int(per["lookAlike"])}
        for p in plants:
            if p["kind"] not in want or not p["a"]["text"].strip() or not p["b"]["text"].strip():
                raise ValueError("plant %s has no kind or no text" % p.get("id"))
    except (OSError, ValueError, KeyError, TypeError) as err:
        raise Unknown("the plants file %s cannot be read (%s)" % (PLANTS_FILE, err))
    for kind, n in want.items():
        have = sum(1 for p in plants if p["kind"] == kind)
        if have < n:
            raise Unknown("the plants file holds %d %s plants, and a pack takes %d" % (have, kind, n))
    return want, plants


def plants_for(pack_no, want, plants):
    """The plants of pack number pack_no (from 0): each kind rotates through its list, so packs differ. The order is a repeat,
    a look-alike, a repeat: a pack that has frames for fewer plants drops the last first, so it keeps a repeat and then a
    look-alike (the look-alike is what stops a reader that names every near pair)."""
    kinds = []
    for kind, n in sorted(want.items(), reverse=True):  # "repeat" before "look-alike"
        pool = [p for p in plants if p["kind"] == kind]
        kinds.append([pool[(pack_no * n + j) % len(pool)] for j in range(n)])
    return [k[r] for r in range(max(len(k) for k in kinds)) for k in kinds if r < len(k)]


# ---- packing --------------------------------------------------------------------------------------------------------

def tokens(text):
    return int(math.ceil(len(text) / float(CHARS_PER_TOKEN)))


def build_blocks(targets, raw, index, pos, new_keys):
    """The ordered blocks to pack. A test block is {"target": unit, "near": [unit, ...]}; a raw block is {"raw": ...}.
    Order is by path then class then line, so a class stays together."""
    blocks = []
    for t in sorted(targets, key=lambda u: (u["path"], u["group"], u["line"])):
        near = [index.units[j] for j, _ in index.nearest(pos[key_of(t)], NEAREST)]
        blocks.append({"target": t, "near": near})
    for r in sorted(raw, key=lambda r: r["path"]):
        chunk, size, parts = [], 0, []
        for line in r["lines"]:
            cost = tokens(line) + 1
            if chunk and size + cost > RAW_CHUNK_TOKENS:
                parts.append(chunk)
                chunk, size = [], 0
            chunk.append(line)
            size += cost
        parts.append(chunk)
        for n, chunk in enumerate(parts, 1):
            blocks.append({"raw": r, "text": "\n".join(chunk), "part": n, "of": len(parts)})
    return blocks


def block_cost(block, shown):
    """Tokens a block adds to a pack, bodies already shown there not counted again."""
    if "raw" in block:
        return tokens(block["text"]) + 30
    cost = 40
    for u in [block["target"]] + block["near"]:
        if key_of(u) not in shown:
            cost += tokens(u["text"]) + 20
    return cost


def split_packs(blocks, want, plants):
    """[(blocks, plants)] each pack filled to PACK_TOKENS counting its plants. Nothing is dropped; a single block over the
    cap stands alone and is returned in `oversize`."""
    packs, oversize = [], []
    current, shown, used = [], set(), 0
    chosen = plants_for(0, want, plants)
    reserve = sum(tokens(p["a"]["text"] + p["b"]["text"]) + 80 for p in chosen)
    for block in blocks:
        cost = block_cost(block, shown)
        if current and used + cost + reserve > PACK_TOKENS:
            packs.append((current, chosen))
            chosen = plants_for(len(packs), want, plants)
            reserve = sum(tokens(p["a"]["text"] + p["b"]["text"]) + 80 for p in chosen)
            current, shown, used = [], set(), 0
            cost = block_cost(block, shown)
        if cost + reserve > PACK_TOKENS:
            oversize.append(block)
        current.append(block)
        used += cost
        if "target" in block:
            shown.update(key_of(u) for u in [block["target"]] + block["near"])
    if current:
        packs.append((current, chosen))
    return packs, oversize


def status_of(u, new_keys):
    return new_keys.get(key_of(u), "old")


def frame_rows(blocks, new_keys):
    """One row for each block a plant may take its frame from: a target with a neighbour for the plant's twin to stand in, else,
    in a pack of raw items only, a raw item. A row holds `i` (the block's place), `a_above` and `b_above` (whether the target's
    header and its first neighbour were shown above it), `ends` (the target is the last of its class), `a` and `b` (the
    (marker, group) header of the target and of its first neighbour) and `fill` (the headers of the other neighbours). A plant is
    Python code, so a raw row is the raw item of a .py file only: under a ".mjs" header it would stand out."""
    def head(u):
        return (status_of(u, new_keys), (u["path"], u["group"]))

    seen, rows = set(), []
    for i, blk in enumerate(blocks):
        if "target" not in blk:
            continue
        t, near = blk["target"], blk["near"]
        if near:
            nxt = blocks[i + 1] if i + 1 < len(blocks) else {}
            rows.append({"i": i, "a_above": key_of(t) in seen, "b_above": key_of(near[0]) in seen,
                         "ends": not ("target" in nxt and (nxt["target"]["path"], nxt["target"]["group"]) == (t["path"], t["group"])),
                         "a": (t["status"], (t["path"], t["group"])), "b": head(near[0]), "fill": [head(u) for u in near[1:]]})
        seen.add(key_of(t))
        seen.update(key_of(u) for u in near)
    return rows or [{"i": i, "a_above": False, "b_above": False, "ends": False, "a": None, "b": None, "fill": []}
                    for i, blk in enumerate(blocks) if "raw" in blk and blk["raw"]["path"].endswith(".py")]


def host_plan(rows):
    """(hosted, short, odd) for plants framed on `rows`, in pack order. A plant whose frame has its header or first neighbour
    shown above needs an earlier plant to list its text first, in the place of a filler neighbour with the header the later
    plant wears (else one of its class, else any), so that the earlier plant's list keeps its classes. `hosted` is {earlier
    plant number: {neighbour place: (later plant number, side)}}; `short` counts texts no earlier plant had a place for,
    `odd` those that took a place of another class."""
    free, hosted, short, odd = [list(enumerate(r["fill"], 1)) for r in rows], {}, 0, 0
    for j, r in enumerate(rows):
        for side in ("a", "b"):
            if not r[side + "_above"]:
                continue
            place = next(((h, f) for h in range(j) for f in free[h] if f[1] == r[side]), None)
            if place is None:  # the same class with another marker keeps the earlier plant's classes as they are
                place = next(((h, f) for h in range(j) for f in free[h] if f[1][1] == r[side][1]), None)
            if place is None:
                place = next(((h, f) for h in range(j) for f in free[h]), None)
                odd += place is not None
            if place is None:
                short += 1
                continue
            free[place[0]].remove(place[1])
            hosted.setdefault(place[0], {})[place[1][0]] = (j, side)
    return hosted, short, odd


def frame_plan(blocks, count, pack_no, new_keys):
    """Up to `count` rows (see frame_rows), one for each plant of a pack, in pack order, spread through the pack by a fixed
    step. Each plant has a row of its own: a pack with frames for fewer plants than `count` gets fewer rows, never one row
    twice. The first plant has nothing above it to stand on, so it takes a frame where nothing is shown above. Each later plant
    takes a real target's frame whose header is shown above, which real targets mostly are (a raw row has no header to show),
    and whose classes fit the places of the earlier plants' neighbour lists (host_plan's `odd` is 0), when some set of frames
    does; failing that, one that fits with another class. The first plant stands near an anchor that moves with the pack
    number, the next ones a fixed gap after it. Fewer rows are taken only when no set of `count` frames fits. Empty when the
    pack holds no block to take a frame from."""
    rows = frame_rows(blocks, new_keys)
    if not rows:
        return []
    anchor, gap = (pack_no * 7 + 3) % len(rows), max(2, len(rows) // 10)

    def search(k, n, picks, allowed_odd):
        if k == n:
            return picks
        low = picks[-1] + 1 if picks else 0
        fits = []
        for r in range(low, len(rows)):
            if k == 0 and (rows[r]["a_above"] or rows[r]["b_above"]):
                continue
            if k > 0 and rows[r]["a"] is not None and not rows[r]["a_above"]:
                continue
            _, short, odd = host_plan([rows[x] for x in picks + [r]])
            if short == 0 and odd <= allowed_odd:
                fits.append(r)
        near = anchor if k == 0 else picks[-1] + gap
        for r in sorted(fits, key=lambda r: abs(r - near))[:12]:
            found = search(k + 1, n, picks + [r], allowed_odd)
            if found:
                return found
        return None

    for n in range(count, 0, -1):
        for allowed_odd in (0, count * 2):
            found = search(0, n, [], allowed_odd)
            if found:
                return sorted((rows[k] for k in found), key=lambda r: (r["i"], r["ends"]))
    return []


def render_pack(pack_id, blocks, chosen, pack_no, new_keys):
    """(text, key): the pack file and its key entry. Ids are neutral and numbered in order of appearance.

    A plant wears the frame of a real target of this pack, so that nothing in a block but its code and its ids sets a plant
    apart (lint/spot_check_frame_measure.py measures it). It stands just before that target, or just after it when the target
    is the last of its class, and takes the target's group and marker. Its twin stands where the target's first neighbour
    stands, with that neighbour's group and marker. Its other neighbours are the target's own, so it lists as many as the
    target does. Where the target's header or first neighbour was shown above, the plant's text is shown above too: an
    earlier plant lists it in place of one of its filler neighbours, one of the same class. In a pack of raw items only, the two
    sides are two raw items with the header of a real .py one. Each plant wears a row of its own; a pack with frames for fewer
    plants than it takes plants fewer, and a pack with no frame to take at all plants none (the key's `fewer` says how many
    short). No plant ever stands in a frame made up for it: such a frame can be told apart."""
    wanted = len(chosen)
    plan = frame_plan(blocks, wanted, pack_no, new_keys)
    chosen = chosen[:len(plan)]  # one row for each plant: a pack with too few frames plants fewer
    framed = list(zip(chosen, plan))
    hosted, short, odd = host_plan(plan)
    items = []
    at_block = {}
    for j, (p, row) in enumerate(framed):
        at_block.setdefault(row["i"], []).append((j, p))
    for i, b in enumerate(blocks):
        items.extend(("plant", p, (b, j)) for j, p in at_block.get(i, []) if not framed[j][1]["ends"])
        items.append(("real", b, None))
        items.extend(("plant", p, (b, j)) for j, p in at_block.get(i, []) if framed[j][1]["ends"])
    ids, locations, plant_keys, groups = {}, {}, [], {}
    out = ["# Pack %s" % pack_id, "", QUESTION.rstrip(), ""]

    def ident(key, where):
        if key not in ids:
            ids[key] = "T%03d" % (len(ids) + 1)
            locations[ids[key]] = where
        return ids[key]

    def plant_id(p, side):
        return ident(("plant", p["id"], side), "planted %s (%s)" % (p["id"], p["kind"]))

    def group(g):
        return groups.setdefault(g, "G%02d" % (len(groups) + 1))

    def code(i, status, g, text, shown):
        head = "### %s [%s] group %s" % (i, status, group(g))
        if shown:
            return [head + " (shown above)", ""]
        return [head, "```", text.rstrip(), "```", ""]

    def real_code(i, u, status, shown):
        return code(i, status, (u["path"], u["group"]), u["text"], shown)

    def plant_header(j, side):
        """(marker, group key) of plant number j's side, the same wherever its text shows."""
        return framed[j][1][side]

    shown_ids = set()
    above = {}  # plant number -> sides whose text an earlier plant has shown
    for places in hosted.values():
        for j, side in places.values():
            above.setdefault(j, set()).add(side)
    for kind, item, frame in items:
        if kind == "real" and "raw" in item:
            i = ident(("raw", item["raw"]["path"], item["part"]), "%s (added lines, part %d of %d)" % (
                item["raw"]["path"], item["part"], item["of"]))
            out += ["### %s [raw] added lines, %s; no old twins" % (i, item["raw"]["why"]), "```", item["text"].rstrip(),
                    "```", ""]
            continue
        if kind == "real":
            t = item["target"]
            tid = ident(key_of(t), label(t))
            out += real_code(tid, t, t["status"], tid in shown_ids)
            shown_ids.add(tid)
            out.append("Nearest to %s, most alike first:" % tid)
            out.append("")
            for u in item["near"]:
                i = ident(key_of(u), label(u))
                out += real_code(i, u, status_of(u, new_keys), i in shown_ids)
                shown_ids.add(i)
            continue
        a, b = plant_id(item, "a"), plant_id(item, "b")
        if "raw" in frame[0]:
            for i, side in ((a, "a"), (b, "b")):
                out += ["### %s [raw] added lines, %s; no old twins" % (i, frame[0]["raw"]["why"]), "```",
                        item[side]["text"].rstrip(), "```", ""]
        else:
            tb, j = frame
            near = tb["near"]
            out += code(a, *plant_header(j, "a"), item["a"]["text"], "a" in above.get(j, ()))
            out += ["Nearest to %s, most alike first:" % a, ""]
            out += code(b, *plant_header(j, "b"), item["b"]["text"], "b" in above.get(j, ()))
            place = hosted.get(j, {})  # later plants whose text this plant lists, by neighbour place
            for k in range(1, len(near)):
                u = near[k]
                if k in place:
                    later, side = place[k]
                    out += code(plant_id(framed[later][0], side), *plant_header(later, side), framed[later][0][side]["text"], False)
                    continue
                i = ident(key_of(u), label(u))
                out += real_code(i, u, status_of(u, new_keys), i in shown_ids)
                shown_ids.add(i)
        plant_keys.append({"plant": item["id"], "kind": item["kind"], "ids": [a, b]})
    text = "\n".join(out) + "\n"
    return text, {"tokens": tokens(text), "plants": plant_keys, "locations": locations, "unhosted": short, "oddhosted": odd,
                  "fewer": wanted - len(chosen)}


# ---- pack mode ------------------------------------------------------------------------------------------------------

def run_pack(args):
    repo = os.path.abspath(args.repo)
    out_dir = os.path.abspath(args.out).rstrip(os.sep)
    key_dir = os.path.abspath(args.key or (out_dir + "-key"))
    if key_dir == out_dir or key_dir.startswith(out_dir + os.sep) or out_dir.startswith(key_dir.rstrip(os.sep) + os.sep):
        raise Unknown("the key folder %s must lie apart from the packs folder %s: neither inside the other" % (key_dir, out_dir))
    old = [os.path.join(out_dir, f) for f in (os.listdir(out_dir) if os.path.isdir(out_dir) else ()) if re.fullmatch(r"pack-\d+\.md", f)]
    old += [os.path.join(key_dir, "key.json")] if os.path.exists(os.path.join(key_dir, "key.json")) else []
    if old:
        raise Unknown("an earlier run is still there (%s): give empty folders, or remove it" % old[0])
    since, head = commit_of(repo, args.since), commit_of(repo, args.head)
    require_range(repo, since, head)
    want, plants = load_plants(repo)
    paths_mod = guard_paths_module()
    units, unsplit = corpus(repo, head, paths_mod)
    files = changed_test_files(repo, since, head, paths_mod)
    targets, raw, notes, left_out = targets_of(repo, since, head, files, units, unsplit)
    raw = [r for r in raw if r["lines"]]
    index = Index(units)
    pos = dict((key_of(u), i) for i, u in enumerate(units))
    new_keys = dict((key_of(t), t["status"]) for t in targets)
    blocks = build_blocks(targets, raw, index, pos, new_keys)
    packs, oversize = split_packs(blocks, want, plants)
    packed = set(key_of(b["target"]) for bl, _ in packs for b in bl if "target" in b)
    lost = [key_of(t) for t in targets if key_of(t) not in packed]
    if lost:
        raise Unknown("%d targets were left out of every pack, the first %s" % (len(lost), lost[0]))
    key = {"since": since, "head": head, "packs": {}}
    total, texts = 0, {}
    for n, (pack_blocks, chosen) in enumerate(packs):
        pack_id = "pack-%02d" % (n + 1)
        texts[pack_id], entry = render_pack(pack_id, pack_blocks, chosen, n, new_keys)
        key["packs"][pack_id] = entry
        total += entry["tokens"]
    os.makedirs(out_dir, exist_ok=True)  # nothing is written before every read above has passed
    os.makedirs(key_dir, exist_ok=True)
    for pack_id, text in texts.items():
        with open(os.path.join(out_dir, pack_id + ".md"), "w", encoding="utf-8") as fh:
            fh.write(text)
    with open(os.path.join(key_dir, "key.json"), "w", encoding="utf-8") as fh:
        json.dump(key, fh, indent=1)
    split = {}
    for n, (pack_blocks, _) in enumerate(packs):
        for b in pack_blocks:
            if "target" in b:
                split.setdefault((b["target"]["path"], b["target"]["group"]), set()).add("pack-%02d" % (n + 1))
    print("since %s, head %s" % (since[:10], head[:10]))
    print("packs folder (give an agent one pack file from it): %s" % out_dir)
    print("key folder (for --score only; give it to no agent): %s" % key_dir)
    print("tests added: %d, edited: %d, packed: %d (every one)" % (
        sum(1 for t in targets if t["status"] == "new"), sum(1 for t in targets if t["status"] == "edited"), len(packed)))
    print("tests with fewer than %d neighbours: %d (alone, with none: %d); a test that shares no telling word with another "
          "is packed with what it has, never padded" % (NEAREST, sum(1 for b in blocks if "target" in b and len(b["near"]) < NEAREST),
                                                       sum(1 for b in blocks if "target" in b and not b["near"])))
    plants_out = [x for e in key["packs"].values() for x in e["plants"]]
    print("planted pairs: %d; earlier appearances no plant could carry: %d, carried in a place of another class: %d" % (
        len(plants_out), sum(e["unhosted"] for e in key["packs"].values()), sum(e["oddhosted"] for e in key["packs"].values())))
    print("packs that took fewer planted pairs than a pack takes, for want of a row each: %d (%d pairs short); a pack's trust rests on "
          "the pairs it did take, and a pack with none is not checked: %d" % (
              sum(1 for e in key["packs"].values() if e["fewer"]), sum(e["fewer"] for e in key["packs"].values()),
              sum(1 for e in key["packs"].values() if not e["plants"])))
    print("raw files (no case splitter, added lines only, no old twins): %d" % len(raw))
    for r in raw:
        print("  %s: %d lines (%s)" % (r["path"], len(r["lines"]), r["why"]))
    print("test-path files left out: %d" % len(left_out))
    for path, why in left_out:
        print("  %s: %s" % (path, why))
    print("packs: %d, estimated tokens: %d (characters / %d, an estimate; a pack holds about %d)" % (
        len(packs), total, CHARS_PER_TOKEN, PACK_TOKENS))
    for pack_id, entry in sorted(key["packs"].items()):
        print("  %s: ~%d tokens, %d planted pairs" % (pack_id, entry["tokens"], len(entry["plants"])))
    for line in notes:
        print(line)
    for path, why in unsplit:
        print("could not split: %s: %s" % (path, why))
    for (path, group), ids in sorted(split.items()):
        if len(ids) > 1:
            print("class split across packs: %s in %s" % (path + ("::" + group if group else ""), ", ".join(sorted(ids))))
    for b in oversize:
        print("over one pack on its own: %s" % (label(b["target"]) if "target" in b else b["raw"]["path"]))
    return 0


# ---- score mode -----------------------------------------------------------------------------------------------------

def read_answer(folder, pack_id):
    """The set of frozenset id pairs a pack's answer file names, or None when the file is missing or holds no object."""
    path = os.path.join(folder, pack_id + ".json") if folder else None
    if not path or not os.path.isfile(path):
        return None
    try:
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
    except (OSError, UnicodeDecodeError) as err:
        raise Unknown("the answer file %s cannot be read as UTF-8 text (%s)" % (path, err))
    decoder, found = json.JSONDecoder(), None
    for m in re.finditer(r"\{", text):  # an agent may wrap its object in prose or a code fence: the last object wins
        try:
            obj, _ = decoder.raw_decode(text, m.start())
        except ValueError:
            continue
        if isinstance(obj, dict) and isinstance(obj.get("repeats"), list):
            found = obj
    if found is None:
        return None
    pairs = set()
    for p in found["repeats"]:
        if isinstance(p, list) and len(p) == 2 and all(isinstance(x, str) for x in p):
            pairs.add(frozenset(p))
    return pairs


def judge(entry, pairs):
    """(found repeats, repeat plants, flagged look-alikes, look-alike plants) of one read. A pack is trusted when it found every
    repeat plant and flagged no look-alike: a look-alike has one sure answer, and a reader that names every near pair would
    otherwise pass."""
    reps = [p for p in entry["plants"] if p["kind"] == "repeat"]
    looks = [p for p in entry["plants"] if p["kind"] == "look-alike"]
    return (sum(1 for p in reps if frozenset(p["ids"]) in pairs), len(reps),
            sum(1 for p in looks if frozenset(p["ids"]) in pairs), len(looks))


def read_is_clean(entry, pairs):
    found, reps, flagged, _ = judge(entry, pairs)
    return found == reps and flagged == 0


def run_score(args):
    try:
        with open(os.path.join(args.score, "key.json"), encoding="utf-8") as fh:
            key = json.load(fh)
        since, head, packs = key["since"], key["head"], key["packs"]
    except (OSError, ValueError, KeyError) as err:
        raise Unknown("the key file in %s cannot be read (%s)" % (args.score, err))
    scored, again, named = [], [], {}
    all_clean = True  # the commit written below hangs on it; CodeQL reads a name with "trust" as a secret and flags the printed commit
    for pack_id in sorted(packs):
        entry = packs[pack_id]
        first = read_answer(args.answers, pack_id)
        second = None
        if first is None or not read_is_clean(entry, first):
            second = read_answer(args.retry, pack_id)
        pairs, twice = (second, True) if second is not None else (first, False)
        if pairs is None:
            scored.append({"pack": pack_id, "score": "unknown: no answer file read", "trusted": False})
            again.append(pack_id)
            all_clean = False
            continue
        found, reps, flagged, looks = judge(entry, pairs)
        clean = read_is_clean(entry, pairs)
        score = "found %d of %d planted repeats; flagged %d of %d look-alikes%s%s" % (
            found, reps, flagged, looks, "; read twice" if twice else "",
            "; no planted pair, so not checked" if not entry["plants"] else "")
        scored.append({"pack": pack_id, "score": score, "trusted": clean})
        if not clean:
            again.append(pack_id)
            all_clean = False
        # Every read's claims are kept: a second read replaces the first read's score, never what the first claimed.
        planted = set(i for p in entry["plants"] for i in p["ids"])
        for read, got in (("first read", first), ("second read", second)):
            for pair in sorted(sorted(p) for p in (got or ())):
                if not (set(pair) & planted):
                    where = tuple(entry["locations"].get(i, "unknown id " + i) for i in pair)
                    named.setdefault((pack_id, where), []).append(read)
    claims = [(pack_id, where, reads, next(s["trusted"] for s in scored if s["pack"] == pack_id))
              for (pack_id, where), reads in sorted(named.items())]
    not_checked = sum(1 for e in packs.values() if not e["plants"])
    last_run = dict(zip(LAST_RUN_FIELDS, (
        datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), scored,
        head if all_clean else since, since, len(packs), not_checked)))
    path = os.path.abspath(args.last_run or os.path.join(args.score, LAST_RUN_FILE))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(last_run, fh, indent=1)
        fh.write("\n")
    os.replace(tmp, path)
    print("last-run file: %s (commit %s)" % (path, last_run["commit"][:10]))
    for s in scored:
        print("  %s: %s%s" % (s["pack"], s["score"], "" if s["trusted"] else " -- NOT TRUSTED"))
    if again and not args.retry:
        print("read once more with a second agent, then score again with --retry: %s" % ", ".join(again))
    elif again:
        print("still not trusted after the second read: %s" % ", ".join(again))
    for pack_id, locs, reads, trusted in claims:
        print("claimed repeat (%s, named by the %s, pack %s): %s" % (
            pack_id, " and the ".join(reads), "trusted" if trusted else "NOT TRUSTED", "  <->  ".join(locs)))
    print(pack_tally(len(packs), not_checked))
    return 0 if all_clean else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--repo", default=".", help="the checkout to read (default: the current folder)")
    ap.add_argument("--since", help="pack mode: the last commit judged")
    ap.add_argument("--out", help="pack mode: the folder to write the packs to")
    ap.add_argument("--key", help="pack mode: the folder to write key.json to, apart from the packs (default: OUT-key)")
    ap.add_argument("--head", default="HEAD", help="pack mode: the tree to rank against (default HEAD)")
    ap.add_argument("--score", metavar="DIR", help="score mode: the key folder that holds key.json (the pack run prints it)")
    ap.add_argument("--answers", help="score mode: the folder of pack-NN.json answers")
    ap.add_argument("--retry", help="score mode: the folder of the second read's answers")
    ap.add_argument("--last-run", help="score mode: the last-run file to write (default: last-run.json in the key folder)")
    args = ap.parse_args(argv)
    try:
        if args.since and args.out and not args.score:
            return run_pack(args)
        if args.score and args.answers and not args.since:
            return run_score(args)
    except Unknown as err:
        print("unknown: %s" % err)
        return 2
    ap.error("give --since and --out, or --score and --answers")


if __name__ == "__main__":
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    sys.exit(main())
