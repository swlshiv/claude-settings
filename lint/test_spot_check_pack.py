#!/usr/bin/env python3
"""Pins for lint/spot_check_pack.py, the weekly test spot check. Pack mode writes the packs a reader checks: every added or
edited test with its nearest tests by shared words, planted pairs whose answers stay in the key file. Score mode reads the
answers, distrusts a pack whose planted repeat it missed or that names a planted look-alike, and writes the last-run file.

Each case runs the script on a throwaway git repo under this run's folder. The score cases patch PACK_TOKENS in-process so
a small fixture fills two packs (setUp checks it). Run: python3 lint/test_spot_check_pack.py
"""
import contextlib
import glob
import io
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import textwrap
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import _test_git  # noqa: E402,F401  test-run signing opt-out (lint/_test_git.py)
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (lint/_test_temp.py)
import spot_check_pack  # noqa: E402

SCRIPT = os.path.join(HERE, "spot_check_pack.py")
RUN = _test_temp.run_folder()
PLANTS_PATH = "lint/spot_check_labelled.json"  # the plants file the brief names; the script reads it from the repo
CLI_TIMEOUT = 120  # a hang guard well above one run: a loop in score mode ends the case here, not the suite
HEADER = re.compile(r"^### (T\d+) \[(new|edited|old|raw)\]")
BLOCK = re.compile(r"^### (T\d+) \[(\w+)\] group (G\d+)\n```\n(.*?)\n```", re.M | re.S)


def plant(pid, kind, a, b, n):
    """A planted pair: two texts the script copies into each pack, with the answer kept only in the key."""
    return {"id": pid, "kind": kind,
            "a": {"text": "def %s(self):\n    self.assertEqual(%d, %d)\n" % (a, n, n)},
            "b": {"text": "def %s(self):\n    self.assertEqual(%d, %d + 0)\n" % (b, n, n)}}


PLANTS = [
    plant("plant-rep-one", "repeat", "test_plant_rep_one_a", "test_plant_rep_one_b", 3),
    plant("plant-rep-two", "repeat", "test_plant_rep_two_a", "test_plant_rep_two_b", 5),
    plant("plant-look-one", "look-alike", "test_plant_look_one_a", "test_plant_look_one_b", 8),
]
PLANT_BY_ID = dict((p["id"], p) for p in PLANTS)


def plant_doc(repeat=2, look=1):
    return {"perPack": {"repeat": repeat, "lookAlike": look}, "plants": PLANTS}


PLANT_DOC = plant_doc()

# The history fixture: a base with a ledger test and 20 unrelated tests; then a commit adds a twin of the ledger test and
# a basket test; then a commit adds a basket twin and edits the ledger's second test. 25 tests in all: the ranking drops
# every word in a tenth of the tests or more, so a corpus under 21 tests ranks nothing at all.
LEDGER_BASE = '''import unittest


class LedgerTests(unittest.TestCase):
    def test_old_twin_reads_the_ledger(self):
        entries = load_entries("ledger-old")
        total = reconcile(entries, currency="eur")
        self.assertEqual(total, 1250)

    def test_edit_me(self):
        self.assertEqual(1, 1)
'''
LEDGER_EDITED = LEDGER_BASE.replace("self.assertEqual(1, 1)\n", "self.assertEqual(2, 2)\n        self.assertTrue(True)\n")
BETA = '''import unittest


class BetaTests(unittest.TestCase):
    def test_new_twin_reads_the_ledger(self):
        entries = load_entries("ledger-new")
        total = reconcile(entries, currency="eur")
        self.assertEqual(total, 1250)

    def test_new_fresh(self):
        basket = build_basket(["apple", "pear"])
        self.assertEqual(len(basket), 2)
'''
GAMMA = '''import unittest


class GammaTests(unittest.TestCase):
    def test_gamma_pair_for_fresh(self):
        basket = build_basket(["plum", "fig"])
        self.assertEqual(len(basket), 2)
'''
FILLER_WORDS = ("alder basalt cobalt dolmen ember fjord garnet hollow icicle juniper kestrel lichen mantle nectar oyster "
                "prairie quarry resin sorrel timber").split()


def method_text(name, word):
    return "def %s(self):\n    self.assertEqual(render(%r), %r)\n" % (name, word, word)


def filler_file(words):
    body = [textwrap.indent(method_text("test_filler_%02d" % i, w), "    ") for i, w in enumerate(words, 1)]
    return "import unittest\n\n\nclass FillerTests(unittest.TestCase):\n" + "\n".join(body) + "\n"


# ---- git and runs ---------------------------------------------------------------------------------------------------

def git(repo, *args):
    run = subprocess.run(["git", "-C", repo, "-c", "user.name=spot check", "-c", "user.email=spot@example.invalid"]
                         + list(args), capture_output=True, text=True)
    if run.returncode != 0:
        raise RuntimeError("fixture git %s failed: %s" % (" ".join(args), run.stderr.strip()))
    return run.stdout


def new_repo(root):
    repo = os.path.join(root, "repo")
    os.makedirs(repo)
    git(repo, "init", "-q", "-b", "main")
    return repo


def commit(repo, files, message):
    for rel, text in files.items():
        path = os.path.join(repo, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if isinstance(text, bytes):
            with open(path, "wb") as fh:
                fh.write(text)
        else:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", message)
    return git(repo, "rev-parse", "HEAD").strip()


def history(root, plants=PLANT_DOC, extra=None, tests=True):
    """(repo, base sha). The base holds the ledger, the fillers and the plants file; later commits add the rest. With
    tests=False the beta and gamma commits are left out, so the extra files are the only change since the base."""
    repo = new_repo(root)
    base_files = {"lint/test_ledger.py": LEDGER_BASE, "lint/test_filler.py": filler_file(FILLER_WORDS)}
    if plants is not None:
        base_files[PLANTS_PATH] = json.dumps(plants, indent=1)
    base = commit(repo, base_files, "Base: the ledger, the fillers and the plants file")
    if tests:
        commit(repo, {"lint/test_beta.py": BETA}, "Add beta: a twin of the ledger test, and a basket test")
        commit(repo, {"lint/test_gamma.py": GAMMA, "lint/test_ledger.py": LEDGER_EDITED},
               "Add gamma: the basket twin, and edit the ledger's second test")
    if extra:
        commit(repo, extra, "Add the extra files")
    return repo, base


def run_cli(args):
    run = subprocess.run([sys.executable, SCRIPT] + args, capture_output=True, text=True, timeout=CLI_TIMEOUT)
    return run.returncode, run.stdout + run.stderr


def pack_cli(repo, since, out, key=None):
    args = ["--repo", repo, "--since", since, "--out", out]
    if key is not None:
        args += ["--key", key]
    return run_cli(args)


def score_cli(pack_dir, answers, last_run, retry=None):
    args = ["--score", pack_dir, "--answers", answers, "--last-run", last_run]
    if retry:
        args += ["--retry", retry]
    return run_cli(args)


def write_answer(folder, pack_id, pairs):
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, pack_id + ".json"), "w", encoding="utf-8") as fh:
        json.dump({"repeats": [list(p) for p in pairs], "notes": "fixture"}, fh)


def read_json(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def read_text(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def key_folder(out):
    """The key folder pack mode writes by default: the packs folder's path with -key appended."""
    return os.path.abspath(out) + "-key"


def load_packs(out):
    """([{id, text, locations, entry}] in key order, the key file read from its own folder, never the packs)."""
    key = read_json(os.path.join(key_folder(out), "key.json"))
    packs = []
    for pid in sorted(key["packs"]):
        with open(os.path.join(out, pid + ".md"), encoding="utf-8") as fh:
            text = fh.read()
        packs.append({"id": pid, "text": text, "locations": key["packs"][pid]["locations"], "entry": key["packs"][pid]})
    return packs, key


def repeat_pairs(entry):
    return [p["ids"] for p in entry["plants"] if p["kind"] == "repeat"]


def group_of(text, marker):
    """The group numbers of the pack blocks whose code holds `marker`."""
    return [group for _, _, group, code in BLOCK.findall(text) if marker in code]


def score_key(since, head):
    """A key file with two packs, each with two planted repeats and one look-alike: the shape pack mode writes."""
    def pack(first):
        ids = ["T%03d" % n for n in range(first, first + 6)]
        return {"tokens": 1, "locations": {}, "plants": [
            {"plant": "plant-rep-one", "kind": "repeat", "ids": ids[0:2]},
            {"plant": "plant-rep-two", "kind": "repeat", "ids": ids[2:4]},
            {"plant": "plant-look-one", "kind": "look-alike", "ids": ids[4:6]}]}
    return {"since": since, "head": head, "packs": {"pack-01": pack(1), "pack-02": pack(7)}}


# ---- what a pack says about a test ----------------------------------------------------------------------------------

def is_named(label, name):
    return re.search(r"::(?:\w+\.)?%s \(line \d+\)$" % re.escape(name), label) is not None


def tid_statuses(pack, name):
    """(id, status) for each id in the pack whose label names the test `name`."""
    found = []
    for tid, where in pack["locations"].items():
        if is_named(where, name):
            m = re.search(r"^### %s \[(\w+)\]" % tid, pack["text"], re.M)
            if m:
                found.append((tid, m.group(1)))
    return found


def nearest_labels(pack, tid):
    """The labels listed under `Nearest to tid`, in order, or None when tid is not a target block. Each block ends with a
    `Nearest to` line, so the next block's own header comes last in the list: it is dropped when a block closes the list."""
    lines = pack["text"].splitlines()
    head = "Nearest to %s, most alike first:" % tid
    if head not in lines:
        return None
    ids, closed = [], False
    for line in lines[lines.index(head) + 1:]:
        if line.startswith("Nearest to "):
            closed = True
            break
        m = HEADER.match(line)
        if m:
            ids.append(m.group(1))
    if closed and ids:
        ids = ids[:-1]
    return [pack["locations"][i] for i in ids]


def target_statuses(pack, name):
    """(id, status) for the test `name` as a target block in the pack, not as someone else's neighbour."""
    return [(tid, status) for tid, status in tid_statuses(pack, name) if nearest_labels(pack, tid) is not None]


def nearest_of(packs, name):
    """The labels nearest to the target block of `name`, or None when no pack holds it as a target."""
    for pack in packs:
        for tid, _ in target_statuses(pack, name):
            return nearest_labels(pack, tid)
    return None


def alone_targets(packs):
    """The labels of every target block whose neighbour list is empty, over all packs."""
    out = []
    for pack in packs:
        for line in pack["text"].splitlines():
            m = HEADER.match(line)
            if m and nearest_labels(pack, m.group(1)) == []:
                out.append(pack["locations"][m.group(1)])
    return out


HEAD_LINE = re.compile(r"^### (T\d+) \[(\w+)\](?: group (G\d+))?(?: \(shown above\))?$")
RAW_LINE = re.compile(r"^### (T\d+) \[raw\] ")
NEAR_LINE = re.compile(r"^Nearest to (T\d+), most alike first:$")


def pack_shape(text):
    """({id: set of (marker, group) over every header the pack shows for it}, {block id: [(id, marker, group), ...]}).
    A block's list runs from its `Nearest to` line to the next block's own header, or to a raw item, as an agent reads it."""
    events = []
    for line in text.splitlines():
        m = HEAD_LINE.match(line)
        if m:
            events.append(("head", m.group(1), m.group(2), m.group(3) or ""))
            continue
        m = RAW_LINE.match(line)
        if m:
            events.append(("raw", m.group(1), "raw", ""))
            continue
        m = NEAR_LINE.match(line)
        if m:
            events.append(("near", m.group(1)))
    own = {}
    for at, ev in enumerate(events):
        if ev[0] == "near":
            own[at] = max(k for k in range(at) if events[k][0] == "head" and events[k][1] == ev[1])
    appear = {}
    for ev in events:
        if ev[0] in ("head", "raw"):
            appear.setdefault(ev[1], set()).add((ev[2], ev[3]))
    lists, nears = {}, sorted(own)
    for n, at in enumerate(nears):
        end = own[nears[n + 1]] if n + 1 < len(nears) else len(events)
        end = min([end] + [k for k in range(at, end) if events[k][0] == "raw"])
        lists[events[at][1]] = [(e[1], e[2], e[3]) for e in events[at + 1:end] if e[0] == "head"]
    return appear, lists


# ---- ranking fixture: six real pairs from the pairs file, copied with `git show` at their parent commits ---------------
# Each row: old name, old text, new name, new text. The pairs file names the old side first. A docstring's triple double
# quotes are single in the literal; the words the ranking reads do not change.
RANK_PAIRS = (
    ('test_dm_green_no_report_between_earlier_reviewer_counts_passes',
     r"""def test_dm_green_no_report_between_earlier_reviewer_counts_passes(self):
    # No report sits between the two spawns, so the window is since the start and the earlier sonnet reviewer
    # counts: "reviewer sonnet" passes. A report between them drops it (the red cases above).
    records = self.turn_records(earlier=[self.REVIEWER_SONNET_EARLY], window=[self.REVIEWER_HAIKU])
    out = self.stop(records, "> **Done** BUILT the guard, PR #5 (reviewer sonnet)\n> **Next** Unstarted: none")
    self.assertIsNone(out, out and out["reason"])""",
     'test_dm_limit_earlier_spawn_model_passes',
     r"""def test_dm_limit_earlier_spawn_model_passes(self):
    # Accepted limit: a Done model name is judged against every spawn in the transcript, not the turn's
    # window alone. The earlier sonnet reviewer lets "reviewer sonnet" pass, though the window's reviewer ran haiku.
    records = self.turn_records(earlier=[self.REVIEWER_SONNET_EARLY], window=[self.REVIEWER_HAIKU])
    out = self.stop(records, "> **Done** BUILT the guard, PR #5 (reviewer sonnet)\n> **Next** Unstarted: none")
    self.assertIsNone(out, out and out["reason"])"""),
    ('test_dm_green_no_report_between_earlier_builder_counts_passes',
     r"""def test_dm_green_no_report_between_earlier_builder_counts_passes(self):
    # As above: the earlier sonnet builder counts, since no report sits between it and the window's opus builder.
    records = self.turn_records(earlier=[self.BUILDER_SONNET], window=[self.BUILDER_OPUS])
    out = self.stop(records, "> **Done** BUILT the guard, PR #5 (builder sonnet)\n> **Next** Unstarted: none")
    self.assertIsNone(out, out and out["reason"])""",
     'test_dm_limit_earlier_builder_spawn_model_passes',
     r"""def test_dm_limit_earlier_builder_spawn_model_passes(self):
    # Accepted limit, as above: the earlier sonnet builder lets "builder sonnet" pass, though the
    # window's builder ran opus.
    records = self.turn_records(earlier=[self.BUILDER_SONNET], window=[self.BUILDER_OPUS])
    out = self.stop(records, "> **Done** BUILT the guard, PR #5 (builder sonnet)\n> **Next** Unstarted: none")
    self.assertIsNone(out, out and out["reason"])"""),
    ('test_08_cwd_not_a_git_repo_counts_as_unknown',
     r"""def test_08_cwd_not_a_git_repo_counts_as_unknown(self):
    project_dir = self.make_project("proj_bad_cwd")
    os.makedirs(os.path.join(project_dir, "memory"), exist_ok=True)
    not_a_repo = os.path.join(self.tmp.name, "plain-dir")
    os.makedirs(not_a_repo, exist_ok=True)
    records = [
        human("start", cwd=not_a_repo),
        tool_use_msg("Write", {
            "file_path": os.path.join(project_dir, "memory", "plan.md"),
            "content": "this sentence has plenty of words to clear the reach floor\n",
        }, id_="write_1"),
        tool_result_msg("write_1"),
    ]
    path = write_transcript(records, os.path.join(project_dir, "s1.jsonl"))
    timeouts = [0]
    counts = ruling_census.scan_transcript(path, project_dir, timeouts)
    self.assertEqual(counts["unknown"], 1)
    self.assertEqual(counts["reach_not_found"], 0)
    self.assertEqual(counts["reach_found"], 0)""",
     'test_02_missing_cwd_counts_as_unknown_never_not_found',
     r"""def test_02_missing_cwd_counts_as_unknown_never_not_found(self):
    project_dir = self.make_project("proj_no_cwd")
    os.makedirs(os.path.join(project_dir, "memory"), exist_ok=True)
    records = [
        human("start"),  # no cwd at all anywhere in this transcript
        tool_use_msg("Write", {
            "file_path": os.path.join(project_dir, "memory", "plan.md"),
            "content": "this sentence has plenty of words to clear the reach floor\n",
        }, id_="write_1"),
        tool_result_msg("write_1"),
    ]
    path = write_transcript(records, os.path.join(project_dir, "s1.jsonl"))
    timeouts = [0]
    counts = ruling_census.scan_transcript(path, project_dir, timeouts)
    self.assertEqual(counts["unknown"], 1)
    self.assertEqual(counts["reach_not_found"], 0)
    self.assertEqual(counts["reach_found"], 0)"""),
    ('test_bash_and_powershell_filters_are_built_from_ready_word',
     r"""def test_bash_and_powershell_filters_are_built_from_ready_word(self):
    '''Each shell tool runs ci_wake through exactly two handlers, the ready row and the confirm row, with these ifs.'''
    ready, confirm = self.ready_word(), self.confirm_word()
    for tool in ("Bash", "PowerShell"):
        with self.subTest(tool=tool):
            got = sorted(str(row[3].get("if")) for row in self.covering(tool))
            self.assertEqual(got, sorted(["%s(*%s*)" % (tool, ready), "%s(*%s*)" % (tool, confirm)]),
                             "ci_wake runs on %s through handlers with if %s" % (tool, got))""",
     'test_bash_and_powershell_filters_also_run_on_merge_confirm',
     r"""def test_bash_and_powershell_filters_also_run_on_merge_confirm(self):
    '''`merge N --confirm` starts the watch of the merge commit's push run, through a handler filtered by CONFIRM_WORD,
    so an ordinary tool call starts no process.'''
    ready, confirm = self.ready_word(), self.confirm_word()
    for tool in ("Bash", "PowerShell"):
        with self.subTest(tool=tool):
            got = sorted(str(row[3].get("if")) for row in self.covering(tool))
            self.assertEqual(got, sorted(["%s(*%s*)" % (tool, ready), "%s(*%s*)" % (tool, confirm)]),
                             "ci_wake runs on %s for a merge --confirm through handlers with if %s" % (tool, got))"""),
    ('case_model_is_haiku_at_xhigh',
     r"""def case_model_is_haiku_at_xhigh():
    run = run_hook(MARK, answer=json.dumps({"ok": True}))
    argv = run.calls[0]["argv"] if run.calls else []
    pairs = list(zip(argv, argv[1:]))
    check("model: --model haiku in argv", ("--model", "haiku") in pairs, argv)
    check("model: --effort xhigh in argv", ("--effort", "xhigh") in pairs, argv)""",
     'case_invoke_model_haiku_xhigh',
     r"""def case_invoke_model_haiku_xhigh():
    captured = {}

    def fake_run(argv, **kwargs):
        captured["argv"], captured["kwargs"] = argv, kwargs
        return _FakeCompletedProcess(0, json.dumps({"result": '{"verdict": "ALLOW"}'}), "")

    _capture_invoke(fake_run)
    argv = captured.get("argv") or []
    pairs = list(zip(argv, argv[1:]))
    timeout = (captured.get("kwargs") or {}).get("timeout")
    check("haiku_xhigh: --model haiku in argv", ("--model", "haiku") in pairs, argv)
    check("haiku_xhigh: --effort xhigh in argv", ("--effort", "xhigh") in pairs, argv)
    check("haiku_xhigh: subprocess gets the module timeout", timeout == dw.MODEL_TIMEOUT, timeout)"""),
    ('test_malformed_roots_non_string_item_refuses',
     r"""def test_malformed_roots_non_string_item_refuses(self):
    path = os.path.join(ROOT, "settings-roots-bad-item.json")
    write(path, json.dumps({"janitor": {"roots": ["~/Developer", 7]}}))
    roots, ok = sweep.load_janitor_roots_setting(path)
    self.assertFalse(ok, "a non-string item must refuse, not be silently dropped")""",
     'test_malformed_roots_not_a_list_refuses',
     r"""def test_malformed_roots_not_a_list_refuses(self):
    path = os.path.join(ROOT, "settings-roots-not-list.json")
    write(path, json.dumps({"janitor": {"roots": "~/Developer"}}))
    roots, ok = sweep.load_janitor_roots_setting(path)
    self.assertFalse(ok, "a bare string is not a list of strings: it must refuse")
    self.assertIsNone(roots)"""),
)

def pad_word(k):
    """A nonsense word from a number: letters only, so the ranking reads it as one word."""
    return "zq" + "".join("abcdefghij"[int(d)] for d in "%03d" % k)


# 200 unrelated tests make the corpus as wide as the real suite's: a word in a tenth of the tests is common, and the pairs'
# own words are not. Each test shares its words with almost none of the others.
DISTRACTORS = []
for _i in range(200):
    _name = "test_pad_%03d" % _i
    DISTRACTORS.append((_name, method_text(_name, pad_word((_i * 37) % 400) + " " + pad_word((_i * 91 + 7) % 400))))

LONELY = """import unittest


class LonelyTests(unittest.TestCase):
    def test_lonely_quokka(self):
        self.assertEqual(wombat(), 'quokka')
"""

# One history for every raw-file row: each text file with no case splitter (the `.sh` row is the green control, the `++` row
# keeps a line that starts with two pluses), a binary file and an empty file. Each row is (path, added lines, a marker
# the pack must hold once, the extension the run names).
RAW_FILES = {
    "lint/test_smoke.sh": "#!/bin/sh\nRAW_LINE_ONE\n",
    "lint/smoke.test.ps1": "Write-Output 'RAW_PS1_LINE'\n",
    "lint/test_view.jsx": "export const RAW_JSX_LINE = 1;\n",
    "lint/pack_test.go": "package lint\n\nvar RAW_GO_LINE = 1\n",
    "lint/test_plus.sh": "++PLUS_LINE_ONE\nPLUS_LINE_TWO\n",
    "lint/test_blob.sh": b"\x00\x01BLOB\x02\n",
    "lint/test_empty.sh": "",
}
RAW_ROWS = (
    ("lint/test_smoke.sh", 2, "RAW_LINE_ONE", ".sh"),
    ("lint/smoke.test.ps1", 1, "RAW_PS1_LINE", ".ps1"),
    ("lint/test_view.jsx", 1, "RAW_JSX_LINE", ".jsx"),
    ("lint/pack_test.go", 3, "RAW_GO_LINE", ".go"),
    ("lint/test_plus.sh", 2, "++PLUS_LINE_ONE", ".sh"),
)
# A Python file the parser cannot read: its added lines go in raw, and a raw plant may stand only on such a Python item.
RAW_PY = {"lint/test_raw_py.py": "def test_raw_py(:\n    RAW_PY_LINE = 1\n"}
LEFT_OUT = (
    ("lint/test_blob.sh", "a binary file"),
    ("lint/test_empty.sh", "no line was added (a deletion, a mode change or an empty file)"),
)


def ranking_file(sides):
    """A test file: each test_ body a method of RankingTests, each case_ body a module function."""
    out = ["import unittest", "", "", "class RankingTests(unittest.TestCase):"]
    for name, body in sides:
        if name.startswith("test_"):
            out += [textwrap.indent(body.rstrip("\n"), "    "), ""]
    for name, body in sides:
        if name.startswith("case_"):
            out += ["", "", body.rstrip("\n")]
    return "\n".join(out) + "\n"


# ---- pack mode ------------------------------------------------------------------------------------------------------

class PackModeTests(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="pack-", dir=RUN)
        self.out = os.path.join(self.root, "packs")

    def test_every_added_and_edited_test_is_a_target_in_some_pack(self):
        repo, base = history(self.root)
        rc, text = pack_cli(repo, base, self.out)
        self.assertEqual(rc, 0, text)
        packs, _ = load_packs(self.out)
        for name, status in (("test_new_twin_reads_the_ledger", "new"), ("test_new_fresh", "new"),
                             ("test_gamma_pair_for_fresh", "new"), ("test_edit_me", "edited")):
            with self.subTest(test=name):
                seen = [s for p in packs for _, s in target_statuses(p, name)]
                self.assertIn(status, seen, "%s is in no pack as an %s target" % (name, status))

    def test_a_new_test_lands_in_one_pack_with_its_twin(self):
        repo, base = history(self.root)
        rc, text = pack_cli(repo, base, self.out)
        self.assertEqual(rc, 0, text)
        packs, _ = load_packs(self.out)
        for new, twin in (("test_new_twin_reads_the_ledger", "test_old_twin_reads_the_ledger"),
                          ("test_gamma_pair_for_fresh", "test_new_fresh")):
            with self.subTest(new=new):
                near = nearest_of(packs, new)
                self.assertIsNotNone(near, "%s is not a target in any pack" % new)
                self.assertTrue(any(is_named(label, twin) for label in near),
                                "%s is not among the nearest of %s" % (twin, new))

    def test_a_file_with_no_case_splitter_goes_in_and_is_named(self):
        repo, base = history(self.root, extra=RAW_FILES)
        rc, text = pack_cli(repo, base, self.out)
        self.assertEqual(rc, 0, text)
        for path, count, _, ext in RAW_ROWS:
            with self.subTest(file=path):
                self.assertIn("%s: %d lines (no case splitter for %s files)" % (path, count, ext), text)
        with self.subTest(part="raw count"):
            self.assertIn("raw files (no case splitter, added lines only, no old twins): %d" % len(RAW_ROWS), text)
        for path, why in LEFT_OUT:
            with self.subTest(file=path):
                self.assertIn("%s: %s" % (path, why), text)
        with self.subTest(part="left-out count"):
            self.assertIn("test-path files left out: %d" % len(LEFT_OUT), text)
        texts = [read_text(p) for p in sorted(glob.glob(os.path.join(self.out, "pack-*.md")))]
        for path, _, marker, _ in RAW_ROWS:
            with self.subTest(file=path):
                self.assertEqual(sum(t.count(marker) for t in texts), 1, "%s is not in one pack, once" % marker)

    def test_an_unparseable_test_file_is_packed_once(self):
        repo, base = history(self.root, extra={"lint/test_broken.py": "def test_broken(:\n    BROKEN_MARKER = 1\n"})
        rc, text = pack_cli(repo, base, self.out)
        self.assertEqual(rc, 0, text)
        packs, _ = load_packs(self.out)
        blocks = sum(p["text"].count("BROKEN_MARKER = 1") for p in packs)
        self.assertEqual(blocks, 1, "the unparseable file's added lines are in %d blocks, not one" % blocks)

    def test_a_target_with_no_shared_word_is_packed_alone(self):
        repo, base = history(self.root, extra={"lint/test_lonely.py": LONELY})
        rc, text = pack_cli(repo, base, self.out)
        self.assertEqual(rc, 0, text)
        packs, _ = load_packs(self.out)
        near = nearest_of(packs, "test_lonely_quokka")
        self.assertIsNotNone(near, "test_lonely_quokka is not a target in any pack")
        self.assertEqual(near, [], "test_lonely_quokka has %d neighbours, not none" % len(near))

    def test_the_printed_alone_count_matches_the_targets_with_no_neighbour(self):
        repo, base = history(self.root, extra={"lint/test_lonely.py": LONELY})
        rc, text = pack_cli(repo, base, self.out)
        self.assertEqual(rc, 0, text)
        packs, _ = load_packs(self.out)
        alone = alone_targets(packs)
        self.assertTrue(any(is_named(label, "test_lonely_quokka") for label in alone),
                        "test_lonely_quokka is not among the targets packed alone")
        m = re.search(r"alone, with none: (\d+)", text)
        self.assertIsNotNone(m, "the printed totals do not count the tests packed alone:\n" + text)
        self.assertEqual(int(m.group(1)), len(alone), "the printed alone count, against the packs")

    def test_printed_totals_match_the_packs(self):
        repo, base = history(self.root)
        rc, text = pack_cli(repo, base, self.out)
        self.assertEqual(rc, 0, text)
        m = re.search(r"tests added: (\d+), edited: (\d+), packed: (\d+)", text)
        self.assertIsNotNone(m, text)
        self.assertEqual(m.groups(), ("3", "1", "4"), "added, edited and packed do not match the fixture")
        packs, _ = load_packs(self.out)
        t = re.search(r"packs: (\d+), estimated tokens: (\d+)", text)
        self.assertIsNotNone(t, text)
        self.assertEqual(int(t.group(1)), len(packs), "the printed pack count")
        self.assertEqual(int(t.group(2)), sum(p["entry"]["tokens"] for p in packs), "the printed total tokens")
        for p in packs:
            self.assertEqual(p["entry"]["tokens"],
                             math.ceil(len(p["text"]) / float(spot_check_pack.CHARS_PER_TOKEN)), p["id"])

    def test_each_pack_holds_its_plants_and_the_answers_stay_in_the_key(self):
        repo, base = history(self.root)
        rc, text = pack_cli(repo, base, self.out)
        self.assertEqual(rc, 0, text)
        names = sorted(os.listdir(self.out))
        self.assertTrue(names and all(re.match(r"pack-\d+\.md$", n) for n in names),
                        "the packs folder holds more than packs: %s" % names)
        self.assertTrue(os.path.isfile(os.path.join(key_folder(self.out), "key.json")), "the key folder holds no key")
        packs, _ = load_packs(self.out)
        for p in packs:
            with self.subTest(pack=p["id"]):
                plants = p["entry"]["plants"]
                kinds = [x["kind"] for x in plants]
                fewer = p["entry"].get("fewer")
                self.assertIsNotNone(fewer, "the key holds no count of the plants this pack is short of")
                self.assertEqual(len(plants) + fewer, 3, "the plants and the shortfall of %s do not make the three it takes"
                                 % p["id"])
                self.assertLessEqual(kinds.count("repeat"), 2, "a pack takes two repeats")
                self.assertLessEqual(kinds.count("look-alike"), 1, "a pack takes one look-alike")
                for x in plants:
                    src = PLANT_BY_ID[x["plant"]]
                    self.assertIn(src["a"]["text"].rstrip(), p["text"], "plant %s: text a is not in the pack" % x["plant"])
                    self.assertIn(src["b"]["text"].rstrip(), p["text"], "plant %s: text b is not in the pack" % x["plant"])
                self.assertNotIn("plant-", p["text"], "the pack names a planted pair")
                self.assertNotIn("planted", p["text"], "the pack labels a planted pair")

    def test_a_planted_pair_wears_its_frame_targets_group_and_marker(self):
        repo, base = history(self.root)
        rc, text = pack_cli(repo, base, self.out)
        self.assertEqual(rc, 0, text)
        packs, _ = load_packs(self.out)
        self.assertTrue(packs and all(p["entry"]["plants"] for p in packs), "the fixture holds no planted pair")
        for p in packs:
            appear, lists = pack_shape(p["text"])
            plant_ids = set(i for x in p["entry"]["plants"] for i in x["ids"])
            real = [t for t in lists if t not in plant_ids]
            for x in p["entry"]["plants"]:
                a = x["ids"][0]
                with self.subTest(pack=p["id"], plant=x["plant"]):
                    self.assertIn(a, lists, "planted block %s has no neighbour list" % a)
                    self.assertTrue(lists[a], "planted block %s lists no neighbour" % a)
                    head = min(appear[a])
                    same = [t for t in real if min(appear[t]) == head]
                    self.assertTrue(same, "no real block wears the group and marker %s of planted block %s" % (head, a))
                    counted = [t for t in same if len(lists[t]) == len(lists[a])]
                    self.assertTrue(counted, "no real block with that group and marker lists %d neighbours, as %s does"
                                    % (len(lists[a]), a))
                    self.assertTrue(any(lists[t][0][1:] == lists[a][0][1:] for t in counted),
                                    "no such block has a first neighbour with the twin's group and marker %s"
                                    % (lists[a][0][1:],))

    def test_every_id_shows_one_marker_and_one_group_in_all_its_appearances(self):
        repo, base = history(self.root)
        rc, text = pack_cli(repo, base, self.out)
        self.assertEqual(rc, 0, text)
        packs, _ = load_packs(self.out)
        self.assertTrue(packs, "the fixture made no pack")
        for p in packs:
            appear, _ = pack_shape(p["text"])
            self.assertTrue(appear, "pack %s shows no id" % p["id"])
            for tid in sorted(appear):
                with self.subTest(pack=p["id"], id=tid):
                    self.assertEqual(len(appear[tid]), 1, "%s shows %s, not one marker and one group"
                                     % (tid, sorted(appear[tid])))

    def test_a_raw_only_pack_frames_each_pair_as_two_raw_items(self):
        # With one Python raw item among the others, each plant's two sides are raw items; with no Python raw item, no plant.
        repo, base = history(self.root, extra={**RAW_FILES, **RAW_PY}, tests=False)
        rc, text = pack_cli(repo, base, self.out)
        self.assertEqual(rc, 0, text)
        packs, _ = load_packs(self.out)
        self.assertTrue(packs and all(p["entry"]["plants"] for p in packs), "the raw-only fixture holds no planted pair")
        for p in packs:
            self.assertEqual(len(p["entry"]["plants"]), 1,
                             "pack %s holds %d plants; a raw-only pack with one Python item holds one" % (
                                 p["id"], len(p["entry"]["plants"])))
        for p in packs:
            appear, _ = pack_shape(p["text"])
            plant_ids = set(i for x in p["entry"]["plants"] for i in x["ids"])
            real = [t for t in appear if t not in plant_ids]
            with self.subTest(pack=p["id"], part="scope"):
                self.assertTrue(real and all(("raw", "") in appear[t] for t in real),
                                "a block of the raw-only pack %s that is no planted pair is not a raw item" % p["id"])
            for x in p["entry"]["plants"]:
                for tid in x["ids"]:
                    with self.subTest(plant=x["plant"], id=tid):
                        self.assertRegex(p["text"], r"(?m)^### %s \[raw\] " % tid, "%s is not a raw item" % tid)
        # The same raw files without the Python one: no raw item is a Python item, so no pack holds a plant.
        no_py = os.path.join(self.root, "no-py")
        repo, base = history(no_py, extra=RAW_FILES, tests=False)
        rc, text = pack_cli(repo, base, os.path.join(no_py, "packs"))
        self.assertEqual(rc, 0, text)
        packs, _ = load_packs(os.path.join(no_py, "packs"))
        self.assertTrue(packs, "the raw-only fixture without a Python item made no pack")
        for p in packs:
            with self.subTest(pack=p["id"]):
                self.assertEqual(p["entry"]["plants"], [], "a pack with no Python raw item holds a planted pair")

    def test_an_unreadable_commit_stops_with_exit_2_and_no_pack(self):
        repo, _ = history(self.root)
        rc, text = pack_cli(repo, "0" * 40, self.out)
        self.assertEqual(rc, 2, text)
        self.assertIn("unknown:", text)
        self.assertEqual(glob.glob(os.path.join(self.out, "pack-*.md")), [])
        self.assertFalse(os.path.exists(os.path.join(key_folder(self.out), "key.json")))

    def test_a_missing_plants_file_stops_with_exit_2_and_no_pack(self):
        repo, base = history(self.root, plants=None)
        rc, text = pack_cli(repo, base, self.out)
        self.assertEqual(rc, 2, text)
        self.assertIn("the plants file %s cannot be read" % PLANTS_PATH, text)
        self.assertEqual(glob.glob(os.path.join(self.out, "pack-*.md")), [])

    def test_too_few_plants_stop_with_exit_2_and_no_pack(self):
        repo, base = history(self.root, plants=plant_doc(repeat=3))
        rc, text = pack_cli(repo, base, self.out)
        self.assertEqual(rc, 2, text)
        self.assertIn("holds 2 repeat plants, and a pack takes 3", text)
        self.assertEqual(glob.glob(os.path.join(self.out, "pack-*.md")), [])

    def test_a_key_folder_inside_the_packs_folder_stops_with_exit_2(self):
        repo, base = history(self.root)
        # The unreadable commit comes second: the key folder's refusal comes before any commit is read.
        for since in (base, "0" * 40):
            for key in (self.out, os.path.join(self.out, "keys")):
                with self.subTest(since=since[:7], key=os.path.basename(key)):
                    rc, text = pack_cli(repo, since, self.out, key=key)
                    self.assertEqual(rc, 2, text)
                    self.assertIn("unknown:", text)
                    self.assertIn("apart from the packs folder", text, "the key folder is not refused before the commit")
                    self.assertEqual(glob.glob(os.path.join(self.out, "pack-*.md")), [])

    def test_a_key_folder_one_level_above_the_packs_stops_with_exit_2(self):
        repo, base = history(self.root)
        keys = os.path.join(self.root, "keys")
        out = os.path.join(keys, "packs")
        rc, text = pack_cli(repo, base, out, key=keys)
        self.assertEqual(rc, 2, text)
        self.assertIn("unknown:", text)
        self.assertIn("apart from the packs folder", text)
        self.assertFalse(os.path.exists(os.path.join(keys, "key.json")), "the key was written into the packs' parent")
        self.assertEqual(glob.glob(os.path.join(out, "pack-*.md")), [])

    def test_a_rerun_into_a_folder_with_old_packs_stops_with_exit_2(self):
        repo, base = history(self.root)
        rc, text = pack_cli(repo, base, self.out)
        self.assertEqual(rc, 0, text)
        old = sorted(glob.glob(os.path.join(self.out, "pack-*.md")))
        self.assertTrue(old, "the first run made no pack")
        before = [read_text(p) for p in old]
        rc, text = pack_cli(repo, base, self.out)
        self.assertEqual(rc, 2, text)
        self.assertIn("an earlier run is still there", text)
        self.assertEqual([read_text(p) for p in old], before, "the rerun changed the packs of the first run")

    def test_a_rerun_with_only_the_key_file_left_stops_with_exit_2(self):
        repo, base = history(self.root)
        rc, text = pack_cli(repo, base, self.out)
        self.assertEqual(rc, 0, text)
        for old in glob.glob(os.path.join(self.out, "pack-*.md")):
            os.remove(old)
        self.assertTrue(os.path.isfile(os.path.join(key_folder(self.out), "key.json")), "the first run wrote no key file")
        rc, text = pack_cli(repo, base, self.out)
        self.assertEqual(rc, 2, text)
        self.assertIn("an earlier run is still there", text)

    def test_a_since_that_is_no_ancestor_of_head_stops_with_exit_2(self):
        repo, _ = history(self.root)
        side = git(repo, "commit-tree", "HEAD^{tree}", "-m", "a commit off the history of head").strip()
        rc, text = pack_cli(repo, side, self.out)
        self.assertEqual(rc, 2, text)
        self.assertIn("unknown:", text)
        self.assertIn("git fetch origin main", text, "the no-ancestor refusal does not name the remedy:\n" + text)
        self.assertEqual(glob.glob(os.path.join(self.out, "pack-*.md")), [])

    def test_a_since_equal_to_head_stops_with_exit_2(self):
        repo, _ = history(self.root)
        head = git(repo, "rev-parse", "HEAD").strip()
        rc, text = pack_cli(repo, head, self.out)
        self.assertEqual(rc, 2, text)
        self.assertIn("unknown:", text)
        self.assertEqual(glob.glob(os.path.join(self.out, "pack-*.md")), [])

    def test_nothing_is_written_before_a_lost_target_stops_with_exit_2(self):
        repo, base = history(self.root)
        real_split = spot_check_pack.split_packs

        def leave_one_target_out(blocks, want, plants):
            packs, oversize = real_split(blocks, want, plants)
            pack_blocks, chosen = packs[0]
            last = [b for b in pack_blocks if "target" in b][-1]
            packs[0] = ([b for b in pack_blocks if b is not last], chosen)
            return packs, oversize

        sink = io.StringIO()
        with mock.patch.object(spot_check_pack, "split_packs", leave_one_target_out), contextlib.redirect_stdout(sink):
            rc = spot_check_pack.main(["--repo", repo, "--since", base, "--out", self.out])
        text = sink.getvalue()
        self.assertEqual(rc, 2, text)
        self.assertIn("left out of every pack", text)
        self.assertEqual(glob.glob(os.path.join(self.out, "pack-*.md")), [], "a pack was written before the stop")
        self.assertFalse(os.path.exists(os.path.join(key_folder(self.out), "key.json")), "the key was written before the stop")

    def test_a_raw_plant_stands_only_on_a_python_raw_item(self):
        # A raw item of a non-Python file names "no case splitter for <ext> files"; the Python file's item names the parser's
        # failure instead. A plant is Python code, so both of its raw sides must take the Python file's item.
        repo, base = history(self.root, extra={**RAW_FILES, **RAW_PY}, tests=False)
        rc, text = pack_cli(repo, base, self.out)
        self.assertEqual(rc, 0, text)
        packs, _ = load_packs(self.out)
        self.assertTrue(any(p["entry"]["plants"] for p in packs), "the fixture holds no planted pair")
        for p in packs:
            for x in p["entry"]["plants"]:
                for tid in x["ids"]:
                    with self.subTest(pack=p["id"], plant=x["plant"], id=tid):
                        m = re.search(r"(?m)^### %s \[raw\] added lines, (.*); no old twins$" % tid, p["text"])
                        self.assertIsNotNone(m, "%s is not a raw item" % tid)
                        self.assertNotIn("no case splitter", m.group(1), "a plant stands on a raw item of another language")

    def test_no_two_plants_of_a_pack_share_a_frame_row(self):
        # One new test with one neighbour gives one frame, so the pack takes one plant. Three are wanted: the key says the
        # pack is two short, and no second plant stands on the frame the first one took.
        root = os.path.join(self.root, "one-frame")
        repo = new_repo(root)
        old = ("test_quokka_old", method_text("test_quokka_old", "quokka"))
        new = ("test_quokka_new", method_text("test_quokka_new", "quokka"))
        commit(repo, {"lint/test_one.py": ranking_file(DISTRACTORS + [old]), PLANTS_PATH: json.dumps(PLANT_DOC, indent=1)},
               "Base: distractors and one old test")
        base = git(repo, "rev-parse", "HEAD").strip()
        commit(repo, {"lint/test_one.py": ranking_file(DISTRACTORS + [old, new])},
               "Add one new test that shares a word with the old one")
        out = os.path.join(root, "packs")
        rc, text = pack_cli(repo, base, out)
        self.assertEqual(rc, 0, text)
        packs, _ = load_packs(out)
        self.assertEqual(len(packs), 1, "the fixture is not one pack")
        entry = packs[0]["entry"]
        self.assertEqual(len(entry["plants"]), 1, "%d plants share the one frame: %s" % (len(entry["plants"]), entry["plants"]))
        self.assertEqual(entry["fewer"], 2, "the pack is not two plants short of its three")


# ---- score mode -----------------------------------------------------------------------------------------------------

class ScoreModeTests(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="score-", dir=RUN)
        self.repo, self.base = history(self.root)
        self.head = git(self.repo, "rev-parse", "HEAD").strip()
        self.answers = os.path.join(self.root, "answers")
        self.last_run = os.path.join(self.root, "stamp.json")
        # Score mode reads the key folder alone, so these cases write a two-pack key by hand: the shape pack mode writes.
        self.key = score_key(self.base, self.head)
        self.keydir = key_folder(os.path.join(self.root, "packs"))
        os.makedirs(self.keydir)
        with open(os.path.join(self.keydir, "key.json"), "w", encoding="utf-8") as fh:
            json.dump(self.key, fh)
        self.second = "pack-02"

    def answer_all(self, folder, right):
        """Write an answer per pack: the planted repeats when right(pack id) holds, none when it does not."""
        for pid, entry in self.key["packs"].items():
            write_answer(folder, pid, repeat_pairs(entry) if right(pid) else [])

    def by_pack(self):
        return dict((p["pack"], p) for p in read_json(self.last_run)["packs"])

    def test_a_missed_repeat_distrusts_only_its_pack(self):
        self.answer_all(self.answers, lambda pid: pid != self.second)
        rc, text = score_cli(self.keydir, self.answers, self.last_run)
        trusted = dict((pid, p["trusted"]) for pid, p in self.by_pack().items())
        self.assertEqual(trusted, dict((pid, pid != self.second) for pid in self.key["packs"]), text)
        self.assertEqual(rc, 1, text)

    def test_the_last_run_keeps_the_old_commit_while_a_pack_is_untrusted(self):
        self.answer_all(self.answers, lambda pid: pid != self.second)
        rc, text = score_cli(self.keydir, self.answers, self.last_run)
        self.assertEqual(read_json(self.last_run)["commit"], self.base, text)

    def test_all_trusted_exits_0_and_the_last_run_takes_the_head(self):
        self.answer_all(self.answers, lambda pid: True)
        rc, text = score_cli(self.keydir, self.answers, self.last_run)
        last_run = read_json(self.last_run)
        self.assertEqual(rc, 0, text)
        self.assertEqual(last_run["commit"], self.head, text)
        self.assertEqual(last_run["packCount"], len(self.key["packs"]))

    def test_pack_output_scores_clean_end_to_end(self):
        root = os.path.join(self.root, "e2e")
        repo, base = history(root)
        head = git(repo, "rev-parse", "HEAD").strip()
        out, answers = os.path.join(root, "packs"), os.path.join(root, "answers")
        rc, text = pack_cli(repo, base, out)
        self.assertEqual(rc, 0, text)
        for pid, entry in read_json(os.path.join(key_folder(out), "key.json"))["packs"].items():
            write_answer(answers, pid, repeat_pairs(entry))
        # No --last-run: the file lands in the key folder, the same from any checkout.
        last_run = os.path.join(key_folder(out), "last-run.json")
        rc, text = run_cli(["--score", key_folder(out), "--answers", answers])
        self.assertTrue(os.path.isfile(last_run), "no last-run file in the key folder:\n" + text)
        self.assertEqual(rc, 0, text)
        self.assertEqual(read_json(last_run)["commit"], head, text)

    def test_a_second_read_that_finds_the_repeat_trusts_the_pack(self):
        self.answer_all(self.answers, lambda pid: pid != self.second)
        retry = os.path.join(self.root, "retry")
        write_answer(retry, self.second, repeat_pairs(self.key["packs"][self.second]))
        rc, text = score_cli(self.keydir, self.answers, self.last_run, retry=retry)
        self.assertEqual(rc, 0, text)
        got = self.by_pack()[self.second]
        self.assertTrue(got["trusted"], got["score"])
        self.assertIn("read twice", got["score"])
        self.assertEqual(read_json(self.last_run)["commit"], self.head)

    def test_a_second_read_that_still_misses_stays_untrusted_and_stops(self):
        self.answer_all(self.answers, lambda pid: pid != self.second)
        retry = os.path.join(self.root, "retry")
        write_answer(retry, self.second, [])
        rc, text = score_cli(self.keydir, self.answers, self.last_run, retry=retry)
        self.assertEqual(rc, 1, text)
        self.assertIn("still not trusted after the second read: %s" % self.second, text)
        got = self.by_pack()[self.second]
        self.assertFalse(got["trusted"], got["score"])
        self.assertIn("read twice", got["score"])
        self.assertEqual(read_json(self.last_run)["commit"], self.base)

    def test_a_pack_with_no_answer_reads_unknown(self):
        self.answer_all(self.answers, lambda pid: True)
        os.remove(os.path.join(self.answers, self.second + ".json"))
        rc, text = score_cli(self.keydir, self.answers, self.last_run)
        self.assertEqual(rc, 1, text)
        got = self.by_pack()[self.second]
        self.assertFalse(got["trusted"], got["score"])
        self.assertIn("unknown", got["score"])

    def test_an_answer_file_that_is_not_utf8_stops_with_exit_2_and_no_last_run(self):
        self.answer_all(self.answers, lambda pid: True)
        with open(os.path.join(self.answers, "pack-01.json"), "wb") as fh:
            fh.write(b'{"repeats": [["T001", "T002"]], "notes": "caf\xe9"}')
        rc, text = score_cli(self.keydir, self.answers, self.last_run)
        self.assertEqual(rc, 2, text)
        self.assertIn("unknown:", text)
        self.assertIn("UTF-8", text)
        self.assertFalse(os.path.exists(self.last_run), "an unknown read wrote a stamp")

    def test_each_reads_claims_are_printed_with_its_read_and_its_packs_trust(self):
        # pack-01: the first read finds one planted repeat and names a pair of its own; the second read finds both
        # repeats and names one more pair. pack-02: its first read finds no planted repeat, and no second read comes.
        self.key["packs"]["pack-01"]["locations"] = {
            "T101": "lint/test_a.py::ATests.test_one (line 1)", "T102": "lint/test_a.py::ATests.test_two (line 4)",
            "T103": "lint/test_b.py::BTests.test_three (line 2)", "T104": "lint/test_b.py::BTests.test_four (line 5)"}
        self.key["packs"]["pack-02"]["locations"] = {
            "T105": "lint/test_c.py::CTests.test_five (line 3)", "T106": "lint/test_c.py::CTests.test_six (line 6)"}
        with open(os.path.join(self.keydir, "key.json"), "w", encoding="utf-8") as fh:
            json.dump(self.key, fh)
        locs = self.key["packs"]["pack-01"]["locations"]
        one, two = repeat_pairs(self.key["packs"]["pack-01"])
        write_answer(self.answers, "pack-01", [one, ["T101", "T102"]])
        write_answer(self.answers, "pack-02", [["T105", "T106"]])
        retry = os.path.join(self.root, "retry")
        write_answer(retry, "pack-01", [one, two, ["T103", "T104"]])
        rc, text = score_cli(self.keydir, self.answers, self.last_run, retry=retry)
        self.assertEqual(rc, 1, text)
        for want in (
                "claimed repeat (pack-01, named by the first read, pack trusted): %s"
                % "  <->  ".join([locs["T101"], locs["T102"]]),
                "claimed repeat (pack-01, named by the second read, pack trusted): %s"
                % "  <->  ".join([locs["T103"], locs["T104"]]),
                "claimed repeat (pack-02, named by the first read, pack NOT TRUSTED): %s"
                % "  <->  ".join([self.key["packs"]["pack-02"]["locations"][i] for i in ("T105", "T106")])):
            with self.subTest(line=want.split(":")[0]):
                self.assertIn(want, text.splitlines(), "the printed claims do not carry the read and the trust")

    def test_a_reading_that_names_a_planted_look_alike_distrusts_its_pack(self):
        # pack-01's reader names both repeats and its planted look-alike; pack-02's reader names only its two repeats.
        look = [p["ids"] for p in self.key["packs"]["pack-01"]["plants"] if p["kind"] == "look-alike"][0]
        write_answer(self.answers, "pack-01", repeat_pairs(self.key["packs"]["pack-01"]) + [look])
        write_answer(self.answers, self.second, repeat_pairs(self.key["packs"][self.second]))
        rc, text = score_cli(self.keydir, self.answers, self.last_run)
        self.assertEqual(rc, 1, text)
        trusted = dict((pid, p["trusted"]) for pid, p in self.by_pack().items())
        self.assertEqual(trusted, {"pack-01": False, self.second: True}, text)

    def test_a_reader_that_names_every_pair_never_passes(self):
        for pid, entry in self.key["packs"].items():
            everything = repeat_pairs(entry) + [p["ids"] for p in entry["plants"] if p["kind"] == "look-alike"]
            write_answer(self.answers, pid, everything)
        rc, text = score_cli(self.keydir, self.answers, self.last_run)
        self.assertEqual(rc, 1, text)
        self.assertEqual([p["trusted"] for p in read_json(self.last_run)["packs"]], [False] * len(self.key["packs"]), text)


# ---- ranking --------------------------------------------------------------------------------------------------------

    def write_key_with_pack_two_empty(self):
        self.key["packs"][self.second]["plants"] = []
        with open(os.path.join(self.keydir, "key.json"), "w", encoding="utf-8") as fh:
            json.dump(self.key, fh)

    def test_a_pack_with_no_planted_pair_says_so_and_is_not_checked(self):
        self.write_key_with_pack_two_empty()
        self.answer_all(self.answers, lambda pid: True)
        rc, text = score_cli(self.keydir, self.answers, self.last_run)
        self.assertIn("no planted pair, so not checked", self.by_pack()[self.second]["score"], text)

    def test_the_last_run_file_and_the_last_line_count_the_packs_that_held_no_plant(self):
        self.write_key_with_pack_two_empty()
        self.answer_all(self.answers, lambda pid: True)
        rc, text = score_cli(self.keydir, self.answers, self.last_run)
        self.assertEqual(read_json(self.last_run).get("notChecked"), 1, text)
        self.assertIn("2 packs, 1 checked, 1 not checked", text.splitlines(), text)


class PlantOrderTests(unittest.TestCase):
    def test_a_one_plant_pack_holds_a_repeat_never_a_look_alike(self):
        plants = [{"id": "R1", "kind": "repeat"}, {"id": "R2", "kind": "repeat"},
                  {"id": "L1", "kind": "look-alike"}, {"id": "L2", "kind": "look-alike"}]
        for pack_no in range(4):
            first = spot_check_pack.plants_for(pack_no, {"repeat": 1, "look-alike": 1}, plants)[0]
            self.assertEqual(first["kind"], "repeat", "pack %d's first plant is a look-alike, not a repeat" % pack_no)


class RankingTests(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="rank-", dir=RUN)
        self.repo = new_repo(self.root)
        old_sides = [(old, body) for old, body, _, _ in RANK_PAIRS] + DISTRACTORS
        new_sides = [(new, body) for _, _, new, body in RANK_PAIRS]
        base = commit(self.repo, {"lint/test_ranking.py": ranking_file(old_sides),
                                  PLANTS_PATH: json.dumps(PLANT_DOC, indent=1)},
                      "Base: the old side of six pairs, and distractors")
        commit(self.repo, {"lint/test_ranking.py": ranking_file(old_sides + new_sides)},
               "Add the new side of the six pairs")
        self.out = os.path.join(self.root, "packs")
        rc, text = pack_cli(self.repo, base, self.out)
        self.assertEqual(rc, 0, text)
        self.packs, _ = load_packs(self.out)

    def test_each_twin_is_within_the_five_nearest(self):
        for old, _, new, _ in RANK_PAIRS:
            with self.subTest(new=new):
                near = nearest_of(self.packs, new)
                self.assertIsNotNone(near, "%s is not a target in any pack" % new)
                self.assertTrue(any(is_named(label, old) for label in near),
                                "twin %s is not within the 5 nearest of %s" % (old, new))


class NeighbourTests(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="neighbour-", dir=RUN)
        self.repo = new_repo(self.root)

    def test_a_test_with_three_telling_matches_gets_those_three_and_no_filler(self):
        matches = ["test_narwhal_alpha", "test_narwhal_bravo", "test_narwhal_charlie"]
        base = commit(self.repo, {"lint/test_telling.py": ranking_file(
                          DISTRACTORS + [(n, method_text(n, "narwhal")) for n in matches]),
                                  PLANTS_PATH: json.dumps(PLANT_DOC, indent=1)},
                      "Base: distractors and three tests with a telling word")
        commit(self.repo, {"lint/test_telling.py": ranking_file(
                   DISTRACTORS + [(n, method_text(n, "narwhal")) for n in matches + ["test_narwhal_delta"]])},
               "Add the target that shares the telling word")
        out = os.path.join(self.root, "packs")
        rc, text = pack_cli(self.repo, base, out)
        self.assertEqual(rc, 0, text)
        packs, _ = load_packs(out)
        near = nearest_of(packs, "test_narwhal_delta")
        self.assertIsNotNone(near, "test_narwhal_delta is not a target in any pack")
        for name in matches:
            self.assertTrue(any(is_named(label, name) for label in near),
                            "%s is not among the neighbours of test_narwhal_delta" % name)
        self.assertEqual(len(near), 3, "test_narwhal_delta has %d neighbours, not the three telling matches: %s"
                         % (len(near), near))


# ---- the case splitter ----------------------------------------------------------------------------------------------------

COMPOUND_SOURCE = """import sys
import unittest


def test_plain_top_level():
    assert True


class PlainTests(unittest.TestCase):
    def test_plain_in_class(self):
        assert True


if sys.platform:
    def test_under_if():
        assert True

try:
    def test_under_try():
        assert True
except ImportError:
    def test_under_except():
        assert True

with open(__file__) as fh:
    def test_under_with():
        assert True


class CompoundTests(unittest.TestCase):
    if sys.platform:
        def test_in_class_under_if(self):
            assert True
"""
COMPOUND_CASES = (  # (class, test): each is a case the parser yields, whatever block holds it
    ("", "test_plain_top_level"),  # the control rows: a plain test is a case on the old code too
    ("PlainTests", "test_plain_in_class"),
    ("", "test_under_if"),
    ("", "test_under_try"),
    ("", "test_under_except"),
    ("", "test_under_with"),
    ("CompoundTests", "test_in_class_under_if"),
)


# A match statement is Python 3.10 syntax, so it sits in its own source: the other rows parse on any Python the lint runs on.
MATCH_SOURCE = """import sys
import unittest


match sys.platform:
    case "linux":
        def test_under_case_arm():
            assert True
    case _:
        class ArmTests(unittest.TestCase):
            def test_in_class_under_case_arm(self):
                assert True
"""
MATCH_CASES = (("", "test_under_case_arm"), ("ArmTests", "test_in_class_under_case_arm"))


class CaseSplitTests(unittest.TestCase):
    def test_a_test_under_if_try_or_with_is_a_case(self):
        units = spot_check_pack.py_units("lint/test_compound.py", COMPOUND_SOURCE)
        found = set((u["group"], u["name"]) for u in units)
        for group, name in COMPOUND_CASES:
            with self.subTest(case=name):
                self.assertIn((group, name), found, "the parser yields no case %s in class %r" % (name, group))

    def test_a_test_under_a_match_arm_is_a_case(self):
        if sys.version_info < (3, 10):
            self.skipTest("the match statement needs Python 3.10")
        units = spot_check_pack.py_units("lint/test_arms.py", MATCH_SOURCE)
        found = set((u["group"], u["name"]) for u in units)
        for group, name in MATCH_CASES:
            with self.subTest(case=name):
                self.assertIn((group, name), found, "the parser yields no case %s in class %r" % (name, group))


# ---- the frame measure ----------------------------------------------------------------------------------------------------

FRAME_SCRIPT = os.path.join(HERE, "spot_check_frame_measure.py")
FRAME_BLOCKS = 60  # at 30 blocks the shared-neighbours field did not clear the corrected threshold
FRAME_AT = (0, 10, 20, 30, 40, 50)  # the places of the planted pairs in a fixture pack, spread evenly through it


def frame_fixture(root, plant_nb, real_nb, shared=False):
    """(packs folder, key folder) for the frame measure: one pack of FRAME_BLOCKS test blocks with the same code, each in a
    group of its own. The planted pairs (places FRAME_AT) list plant_nb neighbours, the other blocks real_nb. A neighbour is a
    filler id with a group of its own, shown above, so the neighbour list is the one thing that tells the two apart. With
    shared=True a planted block lists the neighbours of the block below it, so the two blocks share them: the shared field
    of the frame then tells the plants from the real blocks."""
    packs, keys = os.path.join(root, "packs"), os.path.join(root, "packs-key")
    os.makedirs(packs)
    os.makedirs(keys)
    lists, filler = {}, 101
    for i in range(FRAME_BLOCKS):
        if shared and i in FRAME_AT:
            continue
        lists[i] = ["T%03d" % (filler + k) for k in range(plant_nb if i in FRAME_AT else real_nb)]
        filler += len(lists[i])
    if shared:
        for i in FRAME_AT:
            lists[i] = lists[i + 1]
    lines, plants = ["# Pack pack-01", ""], []
    for i in range(FRAME_BLOCKS):
        tid = "T%03d" % (i + 1)
        lines += ["### %s [new] group G%02d" % (tid, i + 1), "```", "x = 1", "```", "",
                  "Nearest to %s, most alike first:" % tid, ""]
        for fid in lists[i]:
            lines += ["### %s [old] group G%03d (shown above)" % (fid, int(fid[1:])), ""]
        if i in FRAME_AT:
            plants.append({"plant": "plant-%02d" % (i + 1), "kind": "repeat", "ids": [tid, lists[i][0]], "framed": True})
    with open(os.path.join(packs, "pack-01.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    key = {"since": "a" * 40, "head": "b" * 40, "packs": {"pack-01": {"tokens": 1, "locations": {}, "plants": plants}}}
    with open(os.path.join(keys, "key.json"), "w", encoding="utf-8") as fh:
        json.dump(key, fh)
    return packs, keys


def frame_cli(packs, keys):
    run = subprocess.run([sys.executable, FRAME_SCRIPT, packs, keys], capture_output=True, text=True, timeout=CLI_TIMEOUT)
    return run.returncode, run.stdout + run.stderr


class FrameMeasureTests(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="frame-", dir=RUN)

    def test_a_plant_with_one_neighbour_among_targets_with_five_exits_1(self):
        packs, keys = frame_fixture(self.root, plant_nb=1, real_nb=5)
        rc, text = frame_cli(packs, keys)
        self.assertNotIn("Traceback", text, text)
        self.assertEqual(rc, 1, text)
        self.assertIn("pick plants out better than their share", text, text)

    def test_plants_and_targets_with_five_neighbours_each_exit_0(self):
        packs, keys = frame_fixture(self.root, plant_nb=5, real_nb=5)
        rc, text = frame_cli(packs, keys)
        self.assertNotIn("Traceback", text, text)
        self.assertEqual(rc, 0, text)
        self.assertIn("no single-field rule picks plants better than their share", text, text)

    def test_neighbours_the_blocks_beside_it_list_too_pick_plants_exit_1(self):
        packs, keys = frame_fixture(self.root, plant_nb=5, real_nb=5, shared=True)
        rc, text = frame_cli(packs, keys)
        self.assertNotIn("Traceback", text, text)
        self.assertIn("neighbours the blocks above and below list too", text, text)
        self.assertEqual(rc, 1, text)
        self.assertIn("pick plants out better than their share", text, text)

    def test_a_neighbour_list_ends_at_a_raw_item(self):
        # A function-level import: a module-level one would fail every case in this file on a commit with no such module.
        import spot_check_frame_measure
        # The header after the raw item is no neighbour: the list ends at the raw item, whatever follows it.
        text = "\n".join(["### T001 [new] group G01", "```", "x = 1", "```", "", "Nearest to T001, most alike first:", "",
                          "### T002 [old] group G02 (shown above)", "",
                          "### T003 [raw] added lines, lint/test_x.sh; no old twins", "```", "RAW", "```", "",
                          "### T004 [old] group G04 (shown above)", ""])
        blocks, total = spot_check_frame_measure.parse_pack(text)
        self.assertEqual([b["id"] for b in blocks], ["T001"], "the pack's test blocks")
        self.assertEqual([n["id"] for n in blocks[0]["near"]], ["T002"], "the neighbour list runs past the raw item")
        self.assertEqual(total, 2, "the blocks and the raw items are not both counted")


if __name__ == "__main__":
    unittest.main()
