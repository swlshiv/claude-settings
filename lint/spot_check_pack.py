#!/usr/bin/env python3
"""The weekly test spot check: pack every test added or edited since a commit, and score the agents' answers.

    python3 lint/spot_check_pack.py --since COMMIT --out DIR [--head REV]
    python3 lint/spot_check_pack.py --score DIR --answers ANSWERS [--retry RETRY] [--stamp FILE]

Pack mode ranks every test added or edited since COMMIT against every test in the tree at --head (default HEAD), old and
new, by shared words, and writes DIR/pack-NN.md plus DIR/key.json. Each target is packed with its 5 nearest, so a repeat
from another pull request, or an old twin, sits beside it. The rank is never cut by a likeness: the agent reads the nearest
5 whatever their score. A pack holds about PACK_TOKENS tokens. Each pack also holds a few planted pairs from
lint/spot_check_labelled.json under neutral ids; the answers to them go in key.json, never in a pack. Give an agent one
pack file only. It replies with one JSON object, {"repeats": [["T001", "T004"], ...]}, in the form the pack header asks for.

Score mode reads one answer file per pack (ANSWERS/pack-NN.json), scores each against the key, and writes the stamp that the
roadmap build's upkeep row "test spot check" reads (skills/roadmap/build.py spot_check_summary). A pack that missed a planted
repeat is read once more: pass the second read's answers as --retry. It never loops: a pack still missing a plant is
untrusted. The stamp is written to --stamp (default roadmap/data/meta/test-spot-check.json, under the checkout of the record
branch); this script never commits it.

What it reads. Python tests go by the `ast` parser: a `test*` function in a class or at module level, a module-level
`case_*` function, and, in tests/guard/, each top-level call or compound statement (one guard case row). Test paths are
`hooks/guard_paths.is_test_rel`, the one home of that predicate. Any other test file that changed (JS, shell, or a Python file
the parser cannot split) has no case splitter: the lines added since COMMIT go in raw, with no old twins, and the run prints
which files. Test-path files that are not code (JSON, Markdown) are counted and not read.

Exit codes: 0 done; 1 (score only) some pack not trusted, stamp still written; 2 unknown: a commit, plant, key or answer it
cannot read. An unknown read prints `unknown: <why>` and writes no pack and no stamp, never an empty pack.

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
import subprocess
import sys
import textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
PLANTS_FILE = "lint/spot_check_labelled.json"
STAMP_FILE = "roadmap/data/meta/test-spot-check.json"

# About 25,000 tokens a pack. Reason: one Sonnet agent reads one pack, and the median past Sonnet run in this repo ended at
# about 145k tokens of context (plan spot-check-plan, P5), so a pack is about a sixth of that and leaves room for the
# agent's reasoning and its answer. That an agent finds planted repeats at this size is unmeasured: the plants measure it.
PACK_TOKENS = 25000
# A raw chunk is a quarter of a pack at most, so a raw file never fills a pack alone and the chunks pack with tests.
RAW_CHUNK_TOKENS = PACK_TOKENS // 4
NEAREST = 5  # the brief: each target is packed with its 5 nearest
COMMON_SHARE = 0.10  # a word in this share of the cases or more counts toward no match (it names the suite, not the case)
CHARS_PER_TOKEN = 4  # an assumption, as the plan's own estimate (bytes / 4); the run prints it as an estimate

CODE_EXTENSIONS = {".py", ".mjs", ".js", ".ts", ".tsx", ".sh", ".swift", ".java"}
GUARD_ROWS_DIR = "tests/guard/"
COMPOUND = (ast.For, ast.While, ast.If, ast.With, ast.Try)

QUESTION = """\
You are reading tests for repeats. Below, each target test is shown with its nearest tests by shared words. A target marked
[new] or [edited] was added or changed this week; [old] was already in the suite.

Two tests are a REPEAT when no change to the code can be named that fails one and passes the other. Tests that only look
alike are not repeats: rows that each guard one item of a list, or cases whose inputs differ in a way that a change to the
code could tell apart. Read the bodies, not the names.

Reply with one JSON object and nothing after it:
  {"repeats": [["T001", "T004"], ["T007", "T012"]], "notes": "one line per pair: what both check"}
Each pair names two ids from this pack, either order. Name a pair only when both bodies are in this pack. Give an empty list
when you find none. Read test files only through this pack. Raw items hold added lines of shell or JavaScript tests with no
old twins: a repeat there is two items of one pack, or a raw item and a test.
"""


class Unknown(Exception):
    """A read that could not run: reported as `unknown: <why>`, exit 2, never as clear."""


# ---- git ------------------------------------------------------------------------------------------------------------

def git(repo, *args, check=True):
    run = subprocess.run(["git", "-C", repo] + list(args), capture_output=True)
    if run.returncode != 0 and check:
        raise Unknown("git %s failed: %s" % (" ".join(args[:2]), run.stderr.decode("utf-8", "replace").strip()[:200]))
    return run.stdout.decode("utf-8", "replace") if run.returncode == 0 else None


def commit_of(repo, rev):
    out = git(repo, "rev-parse", "--verify", "--quiet", rev + "^{commit}", check=False)
    if not out or not out.strip():
        raise Unknown("the commit %s cannot be read (a shallow checkout may lack it)" % rev)
    return out.strip()


def blobs(repo, rev, paths):
    """{path: text or None} for each path at rev, through one `git cat-file --batch`. None when the path is not there."""
    request = "".join("%s:%s\n" % (rev, p) for p in paths).encode("utf-8")
    run = subprocess.run(["git", "-C", repo, "cat-file", "--batch"], input=request, capture_output=True)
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
    out = git(repo, "diff", "-U0", "--no-color", "-M", since, head, "--", old, new)
    return [l[1:] for l in out.splitlines() if l.startswith("+") and not l.startswith("+++")]


def targets_of(repo, since, head, files, units_at_head, unsplit):
    """(targets, raw, notes): the units added or edited since `since` (each with a `status`), the raw items for files with no
    case splitter, and the lines that say what was and was not read. `unsplit` is [(path, why)] for the Python files the
    parser could not read: each changed one goes in raw here, once, with the parser's reason."""
    notes, targets, raw = [], [], []
    by_path = {}
    for u in units_at_head:
        by_path.setdefault(u["path"], []).append(u)
    code = [f for f in files if os.path.splitext(f[2])[1] in CODE_EXTENSIONS]
    skipped = [f[2] for f in files if os.path.splitext(f[2])[1] not in CODE_EXTENSIONS]
    if skipped:
        notes.append("test-path files not read (not code): %d (%s)" % (len(skipped), ", ".join(sorted(set(
            os.path.splitext(p)[1] or "none" for p in skipped)))))
    py = [f for f in code if f[2].endswith(".py")]
    base = blobs(repo, since, sorted(set(f[1] for f in py))) if py else {}
    for status, old, new in code:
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
        added = added_lines(repo, since, head, old, new)
        if added:
            raw.append({"path": new, "why": why, "lines": added})
    return targets, raw, notes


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
    """The plants of pack number pack_no (from 0): each kind rotates through its list, so packs differ."""
    chosen = []
    for kind, n in sorted(want.items()):
        pool = [p for p in plants if p["kind"] == kind]
        chosen.extend(pool[(pack_no * n + j) % len(pool)] for j in range(n))
    return chosen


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


def render_pack(pack_id, blocks, chosen, pack_no, new_keys):
    """(text, key): the pack file and its key entry. Ids are neutral and numbered in order of appearance; a plant sits at a
    place no rule of its own gives away (a fixed step through the blocks, by pack number)."""
    items = [("real", b) for b in blocks]
    for k, p in enumerate(chosen):
        at = ((pack_no + 1) * 7 + k * 13) % (len(items) + 1)
        items.insert(at, ("plant", p))
    ids, locations, plant_keys, groups = {}, {}, [], {}
    out = ["# Pack %s" % pack_id, "", QUESTION.rstrip(), ""]

    def ident(key, where):
        if key not in ids:
            ids[key] = "T%03d" % (len(ids) + 1)
            locations[ids[key]] = where
        return ids[key]

    def group(g):
        return groups.setdefault(g, "G%02d" % (len(groups) + 1))

    def code(i, u, status, shown):
        head = "### %s [%s] group %s" % (i, status, group((u["path"], u["group"])))
        if shown:
            return [head + " (shown above)", ""]
        return [head, "```", u["text"].rstrip(), "```", ""]

    shown_ids = set()
    for kind, item in items:
        if kind == "real" and "raw" in item:
            i = ident(("raw", item["raw"]["path"], item["part"]), "%s (added lines, part %d of %d)" % (
                item["raw"]["path"], item["part"], item["of"]))
            out += ["### %s [raw] added lines, %s; no old twins" % (i, item["raw"]["why"]), "```", item["text"].rstrip(),
                    "```", ""]
            continue
        if kind == "real":
            t = item["target"]
            tid = ident(key_of(t), label(t))
            out += code(tid, t, t["status"], tid in shown_ids)
            shown_ids.add(tid)
            out.append("Nearest to %s, most alike first:" % tid)
            out.append("")
            for u in item["near"]:
                i = ident(key_of(u), label(u))
                status = "new" if key_of(u) in new_keys and new_keys[key_of(u)] == "new" else (
                    "edited" if key_of(u) in new_keys else "old")
                out += code(i, u, status, i in shown_ids)
                shown_ids.add(i)
            continue
        a = ident(("plant", item["id"], "a"), "planted %s (%s)" % (item["id"], item["kind"]))
        b = ident(("plant", item["id"], "b"), "planted %s (%s)" % (item["id"], item["kind"]))
        pg_a, pg_b = ("plant", item["id"]), ("plant", item["id"], "old")
        out += ["### %s [new] group %s" % (a, group(pg_a)), "```", item["a"]["text"].rstrip(), "```", "",
                "Nearest to %s, most alike first:" % a, "",
                "### %s [old] group %s" % (b, group(pg_b)), "```", item["b"]["text"].rstrip(), "```", ""]
        plant_keys.append({"plant": item["id"], "kind": item["kind"], "ids": [a, b]})
    text = "\n".join(out) + "\n"
    return text, {"tokens": tokens(text), "plants": plant_keys, "locations": locations}


# ---- pack mode ------------------------------------------------------------------------------------------------------

def run_pack(args):
    repo = os.path.abspath(args.repo)
    since, head = commit_of(repo, args.since), commit_of(repo, args.head)
    want, plants = load_plants(repo)
    paths_mod = guard_paths_module()
    units, unsplit = corpus(repo, head, paths_mod)
    files = changed_test_files(repo, since, head, paths_mod)
    targets, raw, notes = targets_of(repo, since, head, files, units, unsplit)
    raw = [r for r in raw if r["lines"]]
    index = Index(units)
    pos = dict((key_of(u), i) for i, u in enumerate(units))
    new_keys = dict((key_of(t), t["status"]) for t in targets)
    blocks = build_blocks(targets, raw, index, pos, new_keys)
    packs, oversize = split_packs(blocks, want, plants)
    os.makedirs(args.out, exist_ok=True)
    key = {"since": since, "head": head, "packs": {}}
    total = 0
    for n, (pack_blocks, chosen) in enumerate(packs):
        pack_id = "pack-%02d" % (n + 1)
        text, entry = render_pack(pack_id, pack_blocks, chosen, n, new_keys)
        with open(os.path.join(args.out, pack_id + ".md"), "w", encoding="utf-8") as fh:
            fh.write(text)
        key["packs"][pack_id] = entry
        total += entry["tokens"]
    with open(os.path.join(args.out, "key.json"), "w", encoding="utf-8") as fh:
        json.dump(key, fh, indent=1)
    packed = set(key_of(b["target"]) for _, (bl, _) in enumerate(packs) for b in bl if "target" in b)
    lost = [key_of(t) for t in targets if key_of(t) not in packed]
    if lost:
        raise Unknown("%d targets were left out of every pack, the first %s" % (len(lost), lost[0]))
    split = {}
    for n, (pack_blocks, _) in enumerate(packs):
        for b in pack_blocks:
            if "target" in b:
                split.setdefault((b["target"]["path"], b["target"]["group"]), set()).add("pack-%02d" % (n + 1))
    print("since %s, head %s (%s)" % (since[:10], head[:10], args.out))
    print("tests added: %d, edited: %d, packed: %d (every one)" % (
        sum(1 for t in targets if t["status"] == "new"), sum(1 for t in targets if t["status"] == "edited"), len(packed)))
    print("tests with fewer than %d neighbours: %d (alone, with none: %d); a test that shares no telling word with another "
          "is packed with what it has, never padded" % (NEAREST, sum(1 for b in blocks if "target" in b and len(b["near"]) < NEAREST),
                                                       sum(1 for b in blocks if "target" in b and not b["near"])))
    print("raw files (no case splitter, added lines only, no old twins): %d" % len(raw))
    for r in raw:
        print("  %s: %d lines (%s)" % (r["path"], len(r["lines"]), r["why"]))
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
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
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
    """(found repeats, repeat plants, flagged look-alikes, look-alike plants) of one read."""
    reps = [p for p in entry["plants"] if p["kind"] == "repeat"]
    looks = [p for p in entry["plants"] if p["kind"] == "look-alike"]
    return (sum(1 for p in reps if frozenset(p["ids"]) in pairs), len(reps),
            sum(1 for p in looks if frozenset(p["ids"]) in pairs), len(looks))


def run_score(args):
    try:
        with open(os.path.join(args.score, "key.json"), encoding="utf-8") as fh:
            key = json.load(fh)
        since, head, packs = key["since"], key["head"], key["packs"]
    except (OSError, ValueError, KeyError) as err:
        raise Unknown("the key file in %s cannot be read (%s)" % (args.score, err))
    stamped, again, claims = [], [], []
    for pack_id in sorted(packs):
        entry = packs[pack_id]
        pairs = read_answer(args.answers, pack_id)
        twice = False
        if pairs is None or judge(entry, pairs)[0] < judge(entry, pairs)[1]:
            second = read_answer(args.retry, pack_id)
            if second is not None:
                pairs, twice = second, True
        if pairs is None:
            stamped.append({"pack": pack_id, "score": "unknown: no answer file read", "trusted": False})
            again.append(pack_id)
            continue
        found, reps, flagged, looks = judge(entry, pairs)
        trusted = found == reps
        score = "found %d of %d planted repeats; flagged %d of %d look-alikes%s" % (
            found, reps, flagged, looks, "; read twice" if twice else "")
        stamped.append({"pack": pack_id, "score": score, "trusted": trusted})
        if not trusted:
            again.append(pack_id)
        if trusted:
            planted = set(i for p in entry["plants"] for i in p["ids"])
            for pair in sorted(sorted(p) for p in pairs):
                if not (set(pair) & planted):
                    claims.append((pack_id, [entry["locations"].get(i, "unknown id " + i) for i in pair]))
    all_trusted = all(s["trusted"] for s in stamped)
    stamp = {"commit": head if all_trusted else since,
             "time": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
             "packCount": len(packs), "packs": stamped}
    os.makedirs(os.path.dirname(os.path.abspath(args.stamp)), exist_ok=True)
    tmp = args.stamp + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(stamp, fh, indent=1)
        fh.write("\n")
    os.replace(tmp, args.stamp)
    print("stamp: %s (commit %s)" % (args.stamp, stamp["commit"][:10]))
    for s in stamped:
        print("  %s: %s%s" % (s["pack"], s["score"], "" if s["trusted"] else " -- NOT TRUSTED"))
    if again and not args.retry:
        print("read once more with a second agent, then score again with --retry: %s" % ", ".join(again))
    elif again:
        print("still not trusted after the second read: %s" % ", ".join(again))
    for pack_id, locs in claims:
        print("claimed repeat (%s): %s" % (pack_id, "  <->  ".join(locs)))
    return 0 if all_trusted else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--repo", default=".", help="the checkout to read (default: the current folder)")
    ap.add_argument("--since", help="pack mode: the last commit judged")
    ap.add_argument("--out", help="pack mode: the folder to write the packs and key.json to")
    ap.add_argument("--head", default="HEAD", help="pack mode: the tree to rank against (default HEAD)")
    ap.add_argument("--score", metavar="DIR", help="score mode: the pack folder that holds key.json")
    ap.add_argument("--answers", help="score mode: the folder of pack-NN.json answers")
    ap.add_argument("--retry", help="score mode: the folder of the second read's answers")
    ap.add_argument("--stamp", default=STAMP_FILE, help="score mode: the stamp file to write")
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
    sys.exit(main())
