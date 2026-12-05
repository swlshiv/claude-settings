#!/usr/bin/env python3
"""Cases for the checked ledger push: lint/check_ledger.py `problems(...)` and bin/push-ledger (ruling 42d, 18:21 CST Dec 3, 2026).

Item-line form, settled from the open sheet's bullets (575 at Dec 3; 404 end in `| PR none`, 117 end in no PR field):

    - <id> <body> | <lane> | <state> | PR <field>

  id     one token: a letter or digit, then letters, digits, `.`, `:`, `_` or `-` (K27, N3, B9.2, step:cull-x)
  body   any text. It may hold `|`, backticks, `#` or quotes. The tail is read from the line end, never from the body.
  tail   the last three ` | ` fields: lane and state (text with no `|`), then `PR <field>`
  field  `none`; or `<n>`, a PR of this repo; or `<repo>#<n>`, another repo's PR, which is not judged.
         A list joins with `, `, as a sheet line with two PR numbers does.
Cite (on a new done entry, or in a --dropped reason): `PR <n>` of this repo whose REST state is MERGED or CLOSED (one read
per cited PR), or `owner <h:mm>` with its date on one line of the owner-decisions sheet. A decision cite proves neither. A dropped
plan path keeps today's cites.
Done sheet: free bullets. An id is the first token of a bullet, and its cite is on that line. Not shape-checked.

Refusal rules, each named in its Problem: SHAPE, L1 (allowed set), L2 (plans named by the open sheet; `--prune`),
L3 (a PR field that is not open), L4 (byte ratchet; line 0 is the whole file), L5 (ids kept), CITE, HANDOFF (pointers
read since the last compaction), UNKNOWN (the merge read failed; remedy "retry").

Stand-ins: `--stand-in PATH` runs the module cases against PATH instead of lint/check_ledger.py, and `--stand-in-cli PATH`
runs the command cases against PATH instead of bin/push-ledger. The red run passes both
(lint/_check_ledger_stub_test.py, lint/_push_ledger_stub_test.py).
Run: python3 lint/test_check_ledger.py
"""
import ast
import contextlib
import datetime
import importlib
import importlib.util
import itertools
import json
import os
import subprocess
import sys
import time
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import _test_git  # noqa: E402  the one home of the commit-signing opt-out (lint/_test_git.py)
import _test_standin  # noqa: E402  the one home of a stand-in program, with its .cmd twin on Windows (lint/_test_standin.py)
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (lint/_test_temp.py)

_test_git.apply(os.environ)  # the fixture repos commit without signing

# A case's fixture names its own repo, so a caller's git or gh variable must not reach it.
for _name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY", "GIT_COMMON_DIR",
              "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GH_REPO"):
    os.environ.pop(_name, None)

OPEN = "ledger/claude-settings-open-work.md"
DONE = "ledger/claude-settings-done-work.md"
GRIPES = "ledger/claude-settings-gripes-owner-decisions.md"
PLAN_A = "ledger/group-plans/plan-a.md"
PLAN_B = "ledger/group-plans/plan-b.md"
PLAN_BIG = "ledger/group-plans/plan-big.md"
RESTART = "ledger/group-plans/restart/r1.md"

K1 = "- K1 make the widget | roles | queued | PR none"
K2 = "- K2 fix the gadget, see plan-a.md | guard split | in build | PR 4232"
N3 = "- N3 tidy `a | b` pipes | roles | queued | PR none"
K8 = "- K8 keep the big plan, see plan-big.md | roles | queued | PR none"
K9_DONE = "- K9 shipped the thing: PR 4100 merged 2026-12-01"
K7 = "- K7 retire the old check | roles | queued | PR none"
HANDOFF_PLAN = "Plans: ledger/group-plans/plan-a.md (K2)"
DECISION = "docs/decisions/memory-is-never-a-rulings-only-home.md"  # committed on the repo's HEAD, outside the base tree
DECISION_SLUG = "memory-is-never-a-rulings-only-home"
DECISION_TEXT = b"# decision\n"
OWNER_A = 'Owner, 18:21 CST Dec 3: "approved".'
OWNER_B = 'Owner, 18:21 CST Dec 3: "approved for now".'
K4 = "- K4 read the plan, see `plan-b.md` | roles | queued | PR none"
K5_OLD = "- K5 old five-field line | owner | queued | answer"
K6_DONE = "- K6 shipped the other thing: PR 4101 merged 2026-12-01"
K2_CLOSED = "- K2 fix the gadget, see plan-a.md | guard split | in build | PR 3354"
K2_NONE = "- K2 fix the gadget, see plan-a.md | guard split | in build | PR none"
K1_CLOSED = "- K1 make the widget | roles | queued | PR 3354"
K1_NONE = "- K1 make the widget | roles | queued | PR none"
K1_OPEN = "- K1 make the widget | roles | queued | PR 4232"
K1_DONE = "- K1 make the widget: PR 3354 merged 2026-12-02"
OWNER_9 = 'Owner, 9:05 CST Dec 3: "answer kept".'
OWNER_0905 = 'Owner, 09:05 CST Dec 3, 2026: "answer kept".'  # the hour padded, and a year on the line
OWNER_2350 = 'Owner, 23:50 CST Dec 3, 2026: "closed items need proof before closing".'
BOM = b"\xef\xbb\xbf"
L3_REMEDY = "move the item to the done sheet with a cite, or name the open PR that replaced it"
L1_OUTSIDE = "move it out of the ledger folder"
L1_LINK = "replace it with a real file or folder"
L1_README = "add README.md to the folder"
# Owner, 23:50 CST Dec 3, 2026: a time alone refuses, so the remedy names the date and the sheet line as well.
L5_REMEDY = ("put it back, move it to the done sheet with a cite, or move its words to the owner-decisions sheet "
             "and pass --dropped K7=owner <h:mm> <zone> <Mon d>, with that time and its date on one line of "
             "the owner-decisions sheet")
FAKE_MERGE = '''import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(HERE, "argv.log"), "a", encoding="utf-8") as log:
    log.write(" ".join(sys.argv[1:]) + "\\n")
with open(os.path.join(HERE, "reviewed.out"), "rb") as out:
    sys.stdout.buffer.write(out.read())
with open(os.path.join(HERE, "reviewed.rc"), encoding="utf-8") as rc:
    sys.exit(int(rc.read().strip()))
'''

CHECK = None  # the module under test, loaded in setUpModule
CLI = None  # the command under test
RUN = None  # this run's folder
STAND_IN = None
STAND_IN_CLI = None
_seq = [0]


def load_module(path):
    spec = importlib.util.spec_from_file_location("check_ledger_under_test", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def setUpModule():
    global CHECK, CLI, RUN
    RUN = _test_temp.run_folder()
    CHECK = load_module(os.path.join(ROOT, STAND_IN or os.path.join("lint", "check_ledger.py")))
    CLI = os.path.join(ROOT, STAND_IN_CLI or os.path.join("bin", "push-ledger"))


def fresh(name):
    _seq[0] += 1
    path = os.path.join(RUN, "%s-%d" % (name, _seq[0]))
    os.makedirs(path)
    return path


# The REST answers of this repo's pull requests, as a case starts with them: MERGED, CLOSED, OPEN, NOTPR (no pull request has the
# number: gh answers HTTP 404) or "fail" (the read breaks: gh answers HTTP 500). A number the table lacks reads as "fail".
DEFAULT_PRS = {"claude-settings": {"4100": "MERGED", "4101": "MERGED", "3354": "CLOSED", "4232": "OPEN"}}

# A gh stand-in: `gh api repos/<owner>/<repo>/pulls/<n>` answers from the case's table (LEDGER_PR_FIXTURE), as gh does. `{owner}` and
# `{repo}` in the path are filled from GH_REPO, or the read fails, as gh fills them. Every call is logged, so a case counts its reads.
PR_STAND_IN = '''#!/usr/bin/env python3
import json
import os
import sys
import time
import uuid

with open(os.environ["LEDGER_PR_FIXTURE"], encoding="utf-8") as handle:
    fixture = json.load(handle)
path = sys.argv[-1]
# One file per call. The check reads pull requests in parallel, and parallel appends to one file lose lines on Windows.
call = os.path.join(fixture["calls"], "%020d.%d.%s" % (time.time_ns(), os.getpid(), uuid.uuid4().hex))
with open(call, "w", encoding="utf-8") as log:
    log.write(path + "\\n")
parts = path.split("/")
if len(parts) != 5 or parts[0] != "repos" or parts[3] != "pulls":
    sys.stderr.write("gh: the stand-in answers only repos/O/R/pulls/N\\n")
    sys.exit(1)
repo = parts[2]
if repo == "{repo}":
    target = os.environ.get("GH_REPO", "")
    if "/" not in target:
        sys.stderr.write("gh: could not determine the current repository\\n")
        sys.exit(1)
    repo = target.split("/", 1)[1]
answer = fixture["repos"].get(repo, {}).get(parts[4], "fail")
if answer == "fail":
    sys.stderr.write("gh: HTTP 500\\n")
    sys.exit(1)
if answer == "NOTPR":
    sys.stderr.write("gh: Not Found (HTTP 404)\\n")
    sys.exit(1)
number = int(parts[4])
json.dump({"number": number, "state": "open" if answer == "OPEN" else "closed", "merged": answer == "MERGED",
           "draft": False, "head": {"ref": "lane", "sha": "a" * 40},
           "html_url": "https://github.com/example/%s/pull/%d" % (repo, number)}, sys.stdout)
'''


class PrStandIn:
    """One case's gh stand-in: its folder, its table file and its call log."""

    def __init__(self, folder):
        self.folder = folder
        self.fixture = os.path.join(folder, "prs.json")
        self.calls = os.path.join(folder, "calls")
        os.makedirs(self.calls)
        _test_standin.write_standin(folder, "gh", PR_STAND_IN)
        self.set_repos(DEFAULT_PRS)

    def set_repos(self, repos):
        with open(self.fixture, "w", encoding="utf-8") as handle:
            json.dump({"calls": self.calls, "repos": repos}, handle)

    def reads(self):
        """The numbers of the pull requests this case asked gh for, in the order the calls started, to the clock's resolution."""
        numbers = []
        for name in sorted(os.listdir(self.calls)):
            with open(os.path.join(self.calls, name), encoding="utf-8") as handle:
                numbers.extend(int(line.rsplit("/", 1)[1]) for line in handle if "/pulls/" in line)
        return numbers


def use_pr_stand_in(case):
    """Put a gh stand-in first on PATH for the case, with the default table. The case's cleanup restores PATH and the fixture name."""
    stand = PrStandIn(fresh("gh"))
    old_path, old_fixture = os.environ.get("PATH", ""), os.environ.get("LEDGER_PR_FIXTURE")
    os.environ["PATH"] = stand.folder + os.pathsep + old_path
    os.environ["LEDGER_PR_FIXTURE"] = stand.fixture

    def restore():
        os.environ["PATH"] = old_path
        if old_fixture is None:
            os.environ.pop("LEDGER_PR_FIXTURE", None)
        else:
            os.environ["LEDGER_PR_FIXTURE"] = old_fixture

    case.addCleanup(restore)
    return stand


def git(cwd, *args):
    done = subprocess.run(["git", "-C", cwd, *args], capture_output=True)
    if done.returncode:
        raise RuntimeError("fixture git %s failed: %s" % (" ".join(args), done.stderr.decode("utf-8", "replace")))
    return done.stdout.decode("utf-8", "replace").strip()


def write_files(folder, files):
    for rel, data in files.items():
        path = os.path.join(folder, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as handle:
            handle.write(data)


def reviewed(numbers):
    """The `merge --reviewed --json` object (merge/merge.py reviewed_json): {readAt, rows} with one row per open PR."""
    rows = [{"number": n, "act": "lane lint", "owner": "lane", "ageHours": 1.0, "red": False,
             "blockedOn": None, "lint": None, "lintHead": None} for n in numbers]
    return json.dumps({"readAt": "2026-12-03T00:00:00Z", "rows": rows}).encode("utf-8")


def sheet(title, *lines):
    return ("# %s\n\n" % title + "".join(line + "\n" for line in lines)).encode("utf-8")


def sized(n):
    """Exactly n bytes of lines under 2,000 bytes each, so only the file-level ratchet can see it."""
    line = b"z" * 99 + b"\n"
    data = line * (n // 100)
    rest = n - len(data)
    if rest:
        data += b"z" * (rest - 1) + b"\n"
    assert len(data) == n
    return data


def item(length, id_="K2"):
    """An open item of exactly `length` bytes that names plan-a.md and holds an open PR."""
    head = "- %s see plan-a.md " % id_
    tail = " | guard split | in build | PR 4232"
    return head + "w" * (length - len(head) - len(tail)) + tail


def long_line(opening, length):
    """One plan line of exactly `length` bytes that starts with `opening`."""
    return (opening + "w" * (length - len(opening)) + "\n").encode("utf-8")


def clean():
    return {
        "README.md": b"# made-up ledger\n",
        OPEN: sheet("made-up open sheet", K1, K2, N3),
        DONE: sheet("made-up done sheet", K9_DONE),
        GRIPES: sheet("made-up owner decisions", OWNER_A),
        PLAN_A: b"# plan a\n",
        RESTART: b"# restart one\n",
    }


def with_files(files, **changes):
    out = dict(files)
    for path, data in changes.items():
        out[path.replace("__", "/")] = data
    return out


def describe(problems):
    return "; ".join("%s %s:%s" % (p.rule, p.path, p.line) for p in problems) or "none"


def line_no(data, needle, exact=False):
    """The number of the first line that holds needle, or that equals it when exact is set."""
    for number, line in enumerate(data.decode("utf-8").split("\n"), 1):
        if (line == needle) if exact else (needle in line):
            return number
    raise RuntimeError("fixture: %r is not in the file" % needle)


def make_repo(base, reviewed_out, rc, repo_only=None):
    """A fixture repo: the base files committed (the base tree the check reads), then repo_only files committed on top,
    so they sit on the repo's HEAD and not in the base tree. A fake merge tool at merge/merge.py prints reviewed_out
    and exits rc. The tool logs each argv to merge/argv.log, so a case counts its reads."""
    repo = fresh("repo")
    git(repo, "init", "-q")
    git(repo, "config", "user.name", "ledger-test")
    git(repo, "config", "user.email", "ledger-test@example.invalid")
    write_files(repo, base)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "base")
    base_tree = git(repo, "rev-parse", "HEAD^{tree}")
    if repo_only:
        write_files(repo, repo_only)
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "repo")
    write_files(repo, {"merge/merge.py": FAKE_MERGE.encode("utf-8"),
                       "merge/reviewed.out": reviewed_out,
                       "merge/reviewed.rc": str(rc).encode("utf-8")})
    return repo, base_tree


def merge_reads(repo):
    path = os.path.join(repo, "merge", "argv.log")
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as handle:
        return [line.strip() for line in handle if line.strip()]


def started_by(call):
    """-> (call's result, the program name of each process the call started), counted by a Popen that wraps the real one."""
    starts = []
    real_popen = subprocess.Popen

    class Counting(real_popen):
        def __init__(self, args, *rest, **kw):
            starts.append(os.path.basename(str(args[0] if isinstance(args, (list, tuple)) else args)))
            super().__init__(args, *rest, **kw)

    subprocess.Popen = Counting
    try:
        result = call()
    finally:
        subprocess.Popen = real_popen
    return result, starts


class StepClock:
    """The clock that hooks/reread_check.py and hooks/precompact_handoff.py read for a PR budget. monotonic() moves 10 seconds
    on each call, from 0, so a case sees the same budget each run and waits for no clock. time() is a fixed moment. Every
    other attribute is the real time module's."""

    def __init__(self):
        self.ticks = itertools.count(0, 10)  # next() is atomic under the GIL, so the read threads share one count

    def monotonic(self):
        return next(self.ticks)

    def time(self):
        return 1800000000.0

    def __getattr__(self, name):
        return getattr(time, name)


class Fixture:
    """One base tree in a fixture repo, and one head ledger folder to judge against it."""

    def __init__(self, base, head, open_prs=(4232,), rc=0, reviewed_out=None, repo_only=None):
        self.repo, self.base_tree = make_repo(base, reviewed_out or reviewed(open_prs), rc, repo_only)
        self.folder = fresh("head")
        write_files(self.folder, head)

    def set_merge(self, rc=None, out=None):
        if rc is not None:
            with open(os.path.join(self.repo, "merge", "reviewed.rc"), "w", encoding="utf-8") as handle:
                handle.write(str(rc))
        if out is not None:
            with open(os.path.join(self.repo, "merge", "reviewed.out"), "wb") as handle:
                handle.write(out)

    def path(self, rel):
        return os.path.join(self.folder, *rel.split("/"))

    def check(self, **kw):
        return CHECK.problems(self.folder, self.base_tree, self.repo, **kw)


class LedgerCase(unittest.TestCase):
    def setUp(self):
        self.prs = use_pr_stand_in(self)

    def base_with_k7(self):
        """The clean base, with K7 open on the open sheet."""
        return with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K1, K2, N3, K7)})

    def absent_plan_case(self):
        """The base has plan-b.md, and the open sheet names it at the base and at the head. The head lacks the file."""
        base = with_files(clean(), **{PLAN_B.replace("/", "__"): b"# plan b\n",
                                       OPEN.replace("/", "__"): sheet("made-up open sheet", K1, K2, N3, K4)})
        head = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K1, K2, N3, K4)})
        return base, head

    def assertClean(self, problems):
        self.assertEqual(problems, [], "expected no refusal, got %s" % describe(problems))

    def assertRefusals(self, problems, expected):
        """expected: (rule, path, line) triples. Each refusal matches one triple, and None in a triple matches any."""
        self.assertEqual(len(problems), len(expected), "expected %d refusal(s) %s, got %s"
                         % (len(expected), expected, describe(problems)))
        left = list(problems)
        for rule, path, line in expected:
            match = [p for p in left if (rule is None or p.rule == rule) and (path is None or p.path == path)
                     and (line is None or p.line == line)]
            self.assertTrue(match, "no %s refusal at %s:%s; got %s" % (rule, path, line, describe(problems)))
            left.remove(match[0])
        for p in problems:
            self.assertTrue(p.remedy, "%s prints no remedy" % p.rule)


class ShapeTests(LedgerCase):
    def test_clean_ledger_passes(self):
        self.assertClean(Fixture(clean(), clean()).check())

    def test_empty_open_sheet_passes(self):
        base = dict(clean())
        del base[PLAN_A]  # no item names it, so it would be an L2 refusal; an empty sheet has no plan to name
        base[OPEN] = sheet("made-up open sheet")
        self.assertClean(Fixture(base, base).check())

    def test_prose_line_in_open_sheet_refused(self):
        head = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K1, K2, N3,
                                                                        "Lanes hold live items only.")})
        self.assertRefusals(Fixture(clean(), head).check(), [("SHAPE", OPEN, line_no(head[OPEN], "Lanes hold"))])

    def test_indented_sub_bullet_refused(self):
        head = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K1, K2, N3,
                                                                        "  - PR 4155 MERGED 06:20")})
        self.assertRefusals(Fixture(clean(), head).check(), [("SHAPE", OPEN, line_no(head[OPEN], "PR 4155"))])

    def test_item_without_pr_field_refused(self):
        head = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K1, K2, N3,
                                                                        "- K5 old five-field line | owner | queued | answer")})
        self.assertRefusals(Fixture(clean(), head).check(), [("SHAPE", OPEN, line_no(head[OPEN], "K5 old"))])

    def test_empty_pr_field_refused(self):
        head = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K1, K2, N3,
                                                                        "- K6 body | roles | queued | PR")})
        self.assertRefusals(Fixture(clean(), head).check(), [("SHAPE", OPEN, line_no(head[OPEN], "K6 body"))])

    def test_item_without_id_refused(self):
        head = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K1, K2, N3,
                                                                        "- | roles | queued | PR none")})
        self.assertRefusals(Fixture(clean(), head).check(), [("SHAPE", OPEN, line_no(head[OPEN], "- | roles"))])

    def test_code_fence_refused(self):
        head = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K1, K2, N3, "```")})
        self.assertRefusals(Fixture(clean(), head).check(), [("SHAPE", OPEN, line_no(head[OPEN], "```"))])

    def test_shape_remedy_names_dropped_and_owner_sheet(self):
        # K5 is an id at the base too, so L5 counts it. The SHAPE remedy must name the way out that L5 accepts.
        base = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K1, K2, N3, K5_OLD)})
        head = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K1, K2, N3, K5_OLD)})
        ps = Fixture(base, head).check()
        self.assertRefusals(ps, [("SHAPE", OPEN, line_no(head[OPEN], "K5 old")), ("L5", OPEN, None)])
        shape = next(p for p in ps if p.rule == "SHAPE")
        self.assertIn("--dropped", shape.remedy, "the SHAPE remedy must name --dropped: %s" % shape.remedy)
        self.assertIn("owner-decisions", shape.remedy, "the SHAPE remedy must name the owner-decisions sheet: %s" % shape.remedy)
        # The id is still on the open sheet, in a line SHAPE refuses. L5 tells the line's form to be fixed, and neither to move
        # nor to drop the id.
        l5 = [p for p in ps if p.rule == "L5"]
        self.assertEqual(len(l5), 1, "expected one L5 refusal: %s" % describe(ps))
        self.assertIn("fix the line's form", l5[0].remedy, "the L5 remedy must say to fix the line's form: %s" % l5[0].remedy)
        for word in ("--dropped", "move"):
            self.assertNotIn(word, l5[0].remedy, "the L5 remedy for a malformed line must not say %r: %s" % (word, l5[0].remedy))

    def test_shape_remedy_path_passes_with_owner_dropped(self):
        # The remedy's own path: the words move to the owner-decisions sheet, the line goes, and --dropped names the id.
        base = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K1, K2, N3, K5_OLD)})
        head = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K1, K2, N3),
                                       GRIPES.replace("/", "__"): sheet("made-up owner decisions", OWNER_A,
                                                                         "Owner, 18:21 CST Dec 3: K5 old five-field line, answer kept.")})
        self.assertClean(Fixture(base, head).check(dropped=["K5=owner 18:21 CST Dec 3"]))

    def test_hash_line_that_is_not_a_heading_refused(self):
        head = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K1, "#3354 closed", K2, N3)})
        self.assertRefusals(Fixture(clean(), head).check(), [("SHAPE", OPEN, line_no(head[OPEN], "#3354 closed"))])

    def test_double_hash_heading_passes(self):
        head = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K1, "## Queue", K2, N3)})
        self.assertClean(Fixture(clean(), head).check())

    def test_bom_on_open_sheet_gives_no_shape_problem_on_line_one(self):
        head = with_files(clean(), **{OPEN.replace("/", "__"): BOM + sheet("made-up open sheet", K1, K2, N3)})
        self.assertClean(Fixture(clean(), head).check())


class ScannerTests(LedgerCase):
    def test_pipe_in_body_passes_and_pr_is_read_from_the_tail(self):
        # The body names a closed PR and holds a `|`; only the tail's PR field counts, and it names an open PR.
        head = with_files(clean(), **{OPEN.replace("/", "__"): sheet(
            "made-up open sheet", K1, "- K2 fix a | b, see plan-a.md, the old try was PR 3354 | guard split | in build | PR 4232", N3)})
        self.assertClean(Fixture(clean(), head).check())

    def test_backtick_fake_tail_in_body_is_not_the_tail(self):
        # A backticked fake tail is body text; the real tail names an open PR.
        head = with_files(clean(), **{OPEN.replace("/", "__"): sheet(
            "made-up open sheet", K1, "- K2 see plan-a.md, not `| x | y | PR 3354` | guard split | in build | PR 4232", N3)})
        self.assertClean(Fixture(clean(), head).check())

    def test_unclosed_backtick_quote_and_hash_in_body_pass(self):
        head = with_files(clean(), **{OPEN.replace("/", "__"): sheet(
            "made-up open sheet", K1, "- K2 see plan-a.md, a lone ` and Don't, # and // | guard split | in build | PR 4232", N3)})
        self.assertClean(Fixture(clean(), head).check())


class AllowedSetTests(LedgerCase):
    def test_file_outside_allowed_set_refused(self):
        head = with_files(clean(), **{"ledger/notes.txt": b"scratch\n"})
        self.assertRefusals(Fixture(clean(), head).check(), [("L1", "ledger/notes.txt", None)])

    def test_unlisted_handoff_file_refused(self):
        head = with_files(clean(), **{"ledger/handoff/not-listed.md": b"# not listed\n"})
        self.assertRefusals(Fixture(clean(), head).check(), [("L1", "ledger/handoff/not-listed.md", None)])

    def test_listed_handoff_file_passes(self):
        names = sorted(CHECK.HANDOFF_FILES)
        self.assertTrue(names, "HANDOFF_FILES is empty: the listed handoff files are not named")
        head = dict(clean())
        head["ledger/handoff/" + names[0]] = b"# listed\n"
        self.assertClean(Fixture(clean(), head).check())

    def test_outside_file_remedy_is_pinned(self):
        head = with_files(clean(), **{"ledger/notes.txt": b"scratch\n"})
        ps = Fixture(clean(), head).check()
        self.assertRefusals(ps, [("L1", "ledger/notes.txt", None)])
        self.assertEqual(ps[0].remedy, L1_OUTSIDE)

    def test_symlinked_or_junction_folder_refused(self):
        fx = Fixture(clean(), clean())
        target = fresh("outside")
        link = os.path.join(fx.folder, "ledger", "linked")
        try:
            os.symlink(target, link, target_is_directory=True)
        except OSError:
            try:
                import _winapi  # Windows only: a junction needs no privilege
                _winapi.CreateJunction(target, link)
            except (ImportError, OSError):
                self.skipTest("this platform makes neither a symlink nor a junction for the case")
        ps = fx.check()
        self.assertRefusals(ps, [("L1", "ledger/linked", None)])
        self.assertEqual(ps[0].remedy, L1_LINK)

    def test_folder_without_readme_remedy_is_pinned(self):
        files = dict(clean())
        del files["README.md"]
        ps = Fixture(files, files).check()
        self.assertRefusals(ps, [("L1", "README.md", None)])
        self.assertEqual(ps[0].remedy, L1_README)

    def test_folder_without_readme_refused_by_the_check(self):
        files = dict(clean())
        del files["README.md"]
        ps = Fixture(files, files).check()
        self.assertTrue(ps, "a folder with no README.md passed the check")
        self.assertTrue(all(p.path == "README.md" for p in ps), "a refusal must name README.md: %s" % describe(ps))


class PlanTests(LedgerCase):
    def test_unnamed_plan_refused_and_remedy_names_prune(self):
        head = dict(clean())
        head["ledger/group-plans/plan-b.md"] = b"# plan b\n"
        ps = Fixture(clean(), head).check()
        self.assertRefusals(ps, [("L2", PLAN_B, None)])
        self.assertIn("--prune", ps[0].remedy, "the L2 remedy must name the flag that clears it")
        self.assertIn("--dropped", ps[0].remedy, "the L2 remedy must name --dropped for a plan in the base tree: %s" % ps[0].remedy)

    def test_plan_named_in_backticks_passes(self):
        head = dict(clean())
        head["ledger/group-plans/plan-b.md"] = b"# plan b\n"
        head[OPEN] = sheet("made-up open sheet", K1, K2, N3, "- K4 read the plan, see `plan-b.md` | roles | queued | PR none")
        self.assertClean(Fixture(clean(), head).check())

    def test_longer_name_does_not_name_the_plan(self):
        head = dict(clean())
        head["ledger/group-plans/plan-b.md"] = b"# plan b\n"
        head[OPEN] = sheet("made-up open sheet", K1, K2, N3, "- K4 retire the old notes, see old-plan-b.md | roles | queued | PR none")
        self.assertRefusals(Fixture(clean(), head).check(), [("L2", PLAN_B, None)])

    def test_restart_plan_unnamed_passes(self):
        head = dict(clean())
        head["ledger/group-plans/restart/r2.md"] = b"# restart two\n"
        self.assertClean(Fixture(clean(), head).check())

    def test_prune_check_never_deletes_and_keeps_named_and_restart(self):
        # The check judges the plan as gone and deletes nothing: bin/push-ledger deletes after a successful push.
        head = dict(clean())
        head["ledger/group-plans/plan-b.md"] = b"# plan b\n"
        fx = Fixture(clean(), head)
        self.assertRefusals(fx.check(), [("L2", PLAN_B, None)])  # the refusal the remedy answers
        self.assertClean(fx.check(prune=True))  # the remedy is accepted by the same tool
        self.assertTrue(os.path.exists(fx.path(PLAN_B)), "the check deleted the unnamed plan; only a clean push may delete it")
        self.assertTrue(os.path.exists(fx.path(PLAN_A)), "--prune deleted a named plan")
        self.assertTrue(os.path.exists(fx.path(RESTART)), "--prune deleted a restart plan")


class PrReadTests(LedgerCase):
    def test_closed_pr_in_open_item_refused(self):
        head = with_files(clean(), **{OPEN.replace("/", "__"): sheet(
            "made-up open sheet", K1, "- K2 fix the gadget, see plan-a.md | guard split | in build | PR 3354", N3)})
        self.assertRefusals(Fixture(clean(), head).check(), [("L3", OPEN, line_no(head[OPEN], "- K2"))])

    def test_multi_entry_field_judges_each_pr(self):
        head = with_files(clean(), **{OPEN.replace("/", "__"): sheet(
            "made-up open sheet", K1, "- K2 fix the gadget, see plan-a.md | guard split | in build | PR 4232, 3354", N3)})
        self.assertRefusals(Fixture(clean(), head).check(), [("L3", OPEN, line_no(head[OPEN], "- K2"))])

    def test_other_repo_pr_is_not_judged(self):
        head = with_files(clean(), **{OPEN.replace("/", "__"): sheet(
            "made-up open sheet", K1, "- K2 fix the gadget, see plan-a.md | guard split | in build | PR otherrepo#1161", N3)})
        self.assertClean(Fixture(clean(), head).check())

    def test_failed_merge_read_is_unknown_and_retry_clears_it(self):
        fx = Fixture(clean(), clean(), rc=1)
        ps = fx.check()
        self.assertRefusals(ps, [("UNKNOWN", None, None)])
        self.assertIn("retry", ps[0].remedy)
        fx.set_merge(rc=0)
        self.assertClean(fx.check())

    def test_unreadable_merge_output_is_unknown(self):
        ps = Fixture(clean(), clean(), reviewed_out=b"not json\n").check()
        self.assertRefusals(ps, [("UNKNOWN", None, None)])

    def test_this_repo_pr_written_with_its_repo_part_is_judged(self):
        # A PR of this repo written as <repo>#<n> is judged like a bare number. This repo is claude-settings.
        for field in ("swlshiv/claude-settings#3354", "claude-settings#3354"):
            with self.subTest(field=field):
                head = with_files(clean(), **{OPEN.replace("/", "__"): sheet(
                    "made-up open sheet", K1, "- K2 fix the gadget, see plan-a.md | guard split | in build | PR " + field, N3)})
                self.assertRefusals(Fixture(clean(), head).check(), [("L3", OPEN, line_no(head[OPEN], "- K2"))])

    def test_this_repo_open_pr_written_with_its_repo_part_passes(self):
        head = with_files(clean(), **{OPEN.replace("/", "__"): sheet(
            "made-up open sheet", K1, "- K2 fix the gadget, see plan-a.md | guard split | in build | PR claude-settings#4232", N3)})
        self.assertClean(Fixture(clean(), head).check())

    def test_dropped_pr_field_while_id_open_refused(self):
        # The base's PR field names a closed PR of this repo. The head drops the field and the id stays open.
        base = with_files(clean(), **{OPEN.replace("/", "__"): sheet(
            "made-up open sheet", K1, "- K2 fix the gadget, see plan-a.md | guard split | in build | PR 3354", N3)})
        head = with_files(clean(), **{OPEN.replace("/", "__"): sheet(
            "made-up open sheet", K1, "- K2 fix the gadget, see plan-a.md | guard split | in build | PR none", N3)})
        self.assertRefusals(Fixture(base, head).check(), [("L3", OPEN, line_no(head[OPEN], "- K2"))])

    def test_dropped_open_pr_field_passes(self):
        head = with_files(clean(), **{OPEN.replace("/", "__"): sheet(
            "made-up open sheet", K1, "- K2 fix the gadget, see plan-a.md | guard split | in build | PR none", N3)})
        self.assertClean(Fixture(clean(), head).check())

    def test_done_cite_read_names_this_repo_not_the_gh_repo_variable(self):
        # gh fills {owner}/{repo} from GH_REPO first. The check reads this repo by name, so another repo's answer for the same
        # number must not stand for it: the number is OPEN in this repo and MERGED in the other.
        self.prs.set_repos({"claude-settings": {"5001": "OPEN"}, "other-repo": {"5001": "MERGED"}})
        os.environ["GH_REPO"] = "elsewhere/other-repo"
        self.addCleanup(os.environ.pop, "GH_REPO", None)
        head = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K1, K2, N3),
                                       DONE.replace("/", "__"): sheet("made-up done sheet", K9_DONE,
                                                                       "- K7 retire the old check: PR 5001 landed 2026-12-02")})
        self.assertRefusals(Fixture(self.base_with_k7(), head).check(), [("CITE", DONE, line_no(head[DONE], "- K7"))])

    def test_unreadable_base_tree_is_unknown(self):
        fx = Fixture(clean(), clean())
        ps = CHECK.problems(fx.folder, "1" * 40, fx.repo)  # no such tree in the repo
        self.assertRefusals(ps, [("UNKNOWN", None, None)])
        self.assertIn("base tree", ps[0].message)

    def test_closed_pr_replaced_by_open_pr_passes(self):
        # The item stays open, and its PR field names the open PR that replaced the closed one.
        base = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K1, K2_CLOSED, N3)})
        self.assertClean(Fixture(base, clean()).check())

    def test_closed_pr_kept_refused(self):
        base = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K1, K2_CLOSED, N3)})
        self.assertRefusals(Fixture(base, base).check(), [("L3", OPEN, line_no(base[OPEN], "- K2"))])

    def test_closed_pr_with_open_pr_listed_refused(self):
        # The closed PR must go, even with the open PR listed beside it.
        base = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K1, K2_CLOSED, N3)})
        head = with_files(clean(), **{OPEN.replace("/", "__"): sheet(
            "made-up open sheet", K1, "- K2 fix the gadget, see plan-a.md | guard split | in build | PR 4232, 3354", N3)})
        self.assertRefusals(Fixture(base, head).check(), [("L3", OPEN, line_no(head[OPEN], "- K2"))])

    def test_l3_prints_the_one_ruled_remedy(self):
        base = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K1, K2_CLOSED, N3)})
        dropped = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K1, K2_NONE, N3)})
        for shape, head in (("kept", base), ("dropped", dropped)):
            with self.subTest(shape=shape):
                ps = Fixture(base, head).check()
                self.assertRefusals(ps, [("L3", OPEN, line_no(head[OPEN], "- K2"))])
                self.assertEqual(ps[0].remedy, L3_REMEDY)

    def test_each_l3_remedy_passes_when_followed(self):
        # The one ruled remedy has two ways out. Each, followed on a closed PR of K1, must pass.
        base = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K1_CLOSED, K2, N3)})
        replaced = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K1_OPEN, K2, N3)})
        moved = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K2, N3),
                                       DONE.replace("/", "__"): sheet("made-up done sheet", K9_DONE, K1_DONE)})
        for shape, kept in (("kept", K1_CLOSED), ("dropped", K1_NONE)):
            with self.subTest(shape=shape):
                head = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", kept, K2, N3)})
                ps = Fixture(base, head).check()
                self.assertRefusals(ps, [("L3", OPEN, line_no(head[OPEN], "- K1"))])
                self.assertIn("name the open PR that replaced it", ps[0].remedy)
                self.assertIn("move the item to the done sheet with a cite", ps[0].remedy)
                self.assertClean(Fixture(base, replaced).check())
                self.assertClean(Fixture(base, moved).check())


class RatchetTests(LedgerCase):
    def test_grown_long_line_refused(self):
        base = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K1, item(2100), N3)})
        head = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K1, item(2200), N3)})
        self.assertRefusals(Fixture(base, head).check(), [("L4", OPEN, line_no(head[OPEN], "- K2"))])

    def test_shrunk_long_line_passes(self):
        base = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K1, item(2200), N3)})
        head = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K1, item(2100), N3)})
        self.assertClean(Fixture(base, head).check())

    def test_new_long_line_refused(self):
        head = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K1, K2, N3, item(2050, "K7"))})
        self.assertRefusals(Fixture(clean(), head).check(), [("L4", OPEN, line_no(head[OPEN], "- K7"))])

    def test_line_of_exactly_2000_bytes_is_not_over(self):
        base = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K1, item(1990), N3)})
        head = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K1, item(2000), N3)})
        self.assertClean(Fixture(base, head).check())

    def test_plan_over_cap_grown_refused(self):
        base = with_files(clean(), **{PLAN_BIG.replace("/", "__"): sized(87600),
                                       OPEN.replace("/", "__"): sheet("made-up open sheet", K1, K2, N3, K8)})
        head = with_files(clean(), **{PLAN_BIG.replace("/", "__"): sized(87700),
                                       OPEN.replace("/", "__"): sheet("made-up open sheet", K1, K2, N3, K8)})
        self.assertRefusals(Fixture(base, head).check(), [("L4", PLAN_BIG, 0)])

    def test_plan_over_cap_shrunk_passes(self):
        base = with_files(clean(), **{PLAN_BIG.replace("/", "__"): sized(87700),
                                       OPEN.replace("/", "__"): sheet("made-up open sheet", K1, K2, N3, K8)})
        head = with_files(clean(), **{PLAN_BIG.replace("/", "__"): sized(87600),
                                       OPEN.replace("/", "__"): sheet("made-up open sheet", K1, K2, N3, K8)})
        self.assertClean(Fixture(base, head).check())

    def test_plan_crossing_the_cap_by_growth_refused(self):
        base = with_files(clean(), **{PLAN_BIG.replace("/", "__"): sized(80000),
                                       OPEN.replace("/", "__"): sheet("made-up open sheet", K1, K2, N3, K8)})
        head = with_files(clean(), **{PLAN_BIG.replace("/", "__"): sized(88000),
                                       OPEN.replace("/", "__"): sheet("made-up open sheet", K1, K2, N3, K8)})
        self.assertRefusals(Fixture(base, head).check(), [("L4", PLAN_BIG, 0)])

    def test_plan_at_exactly_the_cap_passes(self):
        base = with_files(clean(), **{PLAN_BIG.replace("/", "__"): sized(87000),
                                       OPEN.replace("/", "__"): sheet("made-up open sheet", K1, K2, N3, K8)})
        head = with_files(clean(), **{PLAN_BIG.replace("/", "__"): sized(87500),
                                       OPEN.replace("/", "__"): sheet("made-up open sheet", K1, K2, N3, K8)})
        self.assertClean(Fixture(base, head).check())

    def test_done_sheet_over_cap_with_grown_long_line_passes(self):
        # A done line may grow in place: its head line starts with the whole base line. The done sheet is exempt from L4.
        base = with_files(clean(), **{DONE.replace("/", "__"): b"w" * 2099 + b"\n" + sized(88000 - 2100)})
        head = with_files(clean(), **{DONE.replace("/", "__"): b"w" * 2199 + b"\n" + sized(88500 - 2200)})
        self.assertClean(Fixture(base, head).check())

    def test_done_sheet_over_cap_with_new_long_line_passes(self):
        # The done sheet is exempt from L4: it may take a new long line and grow past the cap, and its base lines stay.
        done = b"w" * 2099 + b"\n" + sized(88000 - 2100)
        base = with_files(clean(), **{DONE.replace("/", "__"): done})
        head = with_files(clean(), **{DONE.replace("/", "__"): done + b"w" * 2199 + b"\n"})
        self.assertClean(Fixture(base, head).check())

    def test_owner_decisions_over_cap_grown_passes(self):
        base = with_files(clean(), **{GRIPES.replace("/", "__"): sized(88000)})
        head = with_files(clean(), **{GRIPES.replace("/", "__"): sized(88500)})
        self.assertClean(Fixture(base, head).check())

    def test_plan_line_cut_with_new_opening_words_passes(self):
        # A plan line cut from 3,000 to 2,500 bytes, with new opening words, shrank, so it passes.
        base = with_files(clean(), **{PLAN_A.replace("/", "__"): long_line("old plan opening, one", 3000)})
        head = with_files(clean(), **{PLAN_A.replace("/", "__"): long_line("new plan opening, two", 2500)})
        self.assertClean(Fixture(base, head).check())

    def test_plan_long_line_split_into_lower_excess_passes(self):
        # One 2,300-byte line (300 over the cap) becomes two 2,100-byte lines (200 over in all): the excess shrank.
        base = with_files(clean(), **{PLAN_A.replace("/", "__"): long_line("split plan", 2300)})
        head = with_files(clean(), **{PLAN_A.replace("/", "__"): long_line("split plan, first half", 2100)
                                                              + long_line("split plan, second half", 2100)})
        self.assertClean(Fixture(base, head).check())

    def test_plan_summed_excess_grown_by_new_long_line_refused(self):
        # A new 2,050-byte line adds 50 bytes of excess over the cap, so the summed excess grew.
        base = with_files(clean(), **{PLAN_A.replace("/", "__"): long_line("grow plan", 2100)})
        head = with_files(clean(), **{PLAN_A.replace("/", "__"): long_line("grow plan", 2100)
                                                              + long_line("grow plan, extra", 2050)})
        self.assertRefusals(Fixture(base, head).check(), [("L4", PLAN_A, None)])


class IdTests(LedgerCase):
    def test_id_removed_with_no_home_refused(self):
        head = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K1, K2, N3)})
        ps = Fixture(self.base_with_k7(), head).check()
        self.assertRefusals(ps, [("L5", OPEN, None)])
        self.assertIn("K7", ps[0].message)

    def test_id_moved_to_done_needs_a_merged_or_closed_pr(self):
        # The REST state of the cited PR decides: MERGED or CLOSED proves the new done line. No pull request, an open one, and a
        # read that fails each refuse. The merge tool's open set does not decide a done cite.
        self.prs.set_repos({"claude-settings": {"4100": "MERGED", "3354": "CLOSED", "9999": "NOTPR", "4232": "OPEN", "9998": "fail"}})
        rows = (
            ("merged", "- K7 retire the old check: PR 4100 merged 2026-12-02", None),
            ("closed", "- K7 retire the old check: PR 3354 closed 2026-12-02", None),
            ("not a PR", "- K7 retire the old check: PR 9999 merged 2026-12-02", "CITE"),
            ("open", "- K7 retire the old check: PR 4232 landed 2026-12-02", "CITE"),
            ("unknown", "- K7 retire the old check: PR 9998 merged 2026-12-02", "UNKNOWN"),
        )
        for name, line, refusal in rows:
            with self.subTest(row=name):
                head = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K1, K2, N3),
                                               DONE.replace("/", "__"): sheet("made-up done sheet", K9_DONE, line)})
                fx = Fixture(self.base_with_k7(), head)
                if refusal is None:
                    self.assertClean(fx.check())
                elif refusal == "CITE":
                    self.assertRefusals(fx.check(), [("CITE", DONE, line_no(head[DONE], "- K7"))])
                else:
                    self.assertRefusals(fx.check(), [("UNKNOWN", None, None)])

    def test_continuation_line_under_a_new_bullet_needs_no_cite_of_its_own(self):
        head = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K1, K2, N3),
                                       DONE.replace("/", "__"): sheet("made-up done sheet", K9_DONE,
                                                                       "- K7 retire the old check: PR 4100 merged 2026-12-02",
                                                                       "  rolled out in two steps, with no cite of its own")})
        self.assertClean(Fixture(self.base_with_k7(), head).check())

    def test_text_appended_to_an_old_done_line_is_not_a_new_entry(self):
        # K9's done line is in the base. Text added to its end is growth (L6), not a new entry, so it needs no cite.
        head = with_files(clean(), **{DONE.replace("/", "__"): sheet("made-up done sheet",
                                                                     K9_DONE + ", and the follow-up was not needed")})
        self.assertClean(Fixture(clean(), head).check())

    def test_new_bullet_cut_from_an_old_done_line_needs_proof(self):
        # K9's done line is in the base. A new bullet that holds only its opening words is a new entry, not growth: it has no cite.
        head = with_files(clean(), **{DONE.replace("/", "__"): sheet("made-up done sheet", K9_DONE, "- K9 shipped the thing")})
        self.assertRefusals(Fixture(clean(), head).check(),
                            [("CITE", DONE, line_no(head[DONE], "- K9 shipped the thing", exact=True))])

    def test_id_leaving_with_only_an_old_base_done_line_refused(self):
        # K7's done line is an old base line, with a decision cite or a PR cite. Its id leaving the open sheet needs a new entry.
        for line in ("- K7 retire the old check: decision " + DECISION_SLUG, "- K7 retire the old check: PR 4100 merged 2026-12-01"):
            with self.subTest(line=line):
                base = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K1, K2, N3, K7),
                                               DONE.replace("/", "__"): sheet("made-up done sheet", K9_DONE, line)})
                head = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K1, K2, N3),
                                               DONE.replace("/", "__"): sheet("made-up done sheet", K9_DONE, line)})
                self.assertRefusals(Fixture(base, head, repo_only={DECISION: DECISION_TEXT}).check(), [("L5", OPEN, None)])

    def test_id_leaving_with_a_new_proven_entry_passes(self):
        base = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K1, K2, N3, K7),
                                       DONE.replace("/", "__"): sheet("made-up done sheet", K9_DONE,
                                                                       "- K7 retire the old check: decision " + DECISION_SLUG)})
        head = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K1, K2, N3),
                                       DONE.replace("/", "__"): sheet("made-up done sheet", K9_DONE,
                                                                       "- K7 retire the old check: decision " + DECISION_SLUG,
                                                                       "- K7 retire the old check: PR 4100 merged 2026-12-02")})
        self.assertClean(Fixture(base, head, repo_only={DECISION: DECISION_TEXT}).check())

    def test_id_moved_to_done_without_cite_refused(self):
        head = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K1, K2, N3),
                                       DONE.replace("/", "__"): sheet("made-up done sheet", K9_DONE,
                                                                       "- K7 retire the old check: landed")})
        self.assertRefusals(Fixture(self.base_with_k7(), head).check(), [("CITE", DONE, line_no(head[DONE], "- K7"))])

    def test_done_cite_naming_an_open_pr_refused(self):
        head = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K1, K2, N3),
                                       DONE.replace("/", "__"): sheet("made-up done sheet", K9_DONE,
                                                                       "- K7 retire the old check: PR 4232 open")})
        self.assertRefusals(Fixture(self.base_with_k7(), head).check(), [("CITE", DONE, line_no(head[DONE], "- K7"))])

    def test_other_id_in_done_is_not_a_home(self):
        # K70 starts with K7 but is a different id, so K7 has no home.
        head = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K1, K2, N3),
                                       DONE.replace("/", "__"): sheet("made-up done sheet", K9_DONE,
                                                                       "- K70 something else: PR 4100 merged")})
        self.assertRefusals(Fixture(self.base_with_k7(), head).check(), [("L5", OPEN, None)])

    def test_dropped_with_each_proof_form_passes(self):
        head = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K1, K2, N3)})
        for reason in ("PR 4100 merged", "owner 18:21 CST Dec 3"):
            with self.subTest(reason=reason):
                self.assertClean(Fixture(self.base_with_k7(), head).check(dropped=["K7=" + reason]))

    def test_dropped_decision_cite_refused(self):
        # Owner, 23:50 CST Dec 3, 2026: a decision cite no longer frees a dropped id, since it may disagree with stale rulings on main.
        head = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K1, K2, N3)})
        fx = Fixture(self.base_with_k7(), head, repo_only={DECISION: DECISION_TEXT})
        self.assertRefusals(fx.check(dropped=["K7=decision " + DECISION_SLUG]), [("CITE", None, None)])

    def test_dropped_pr_reason_follows_the_rest_state(self):
        # The `--dropped` reason takes a PR of this repo by the same REST read as a done line: MERGED or CLOSED frees the id.
        self.prs.set_repos({"claude-settings": {"4100": "MERGED", "3354": "CLOSED", "9999": "NOTPR", "4232": "OPEN", "9998": "fail"}})
        head = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K1, K2, N3)})
        rows = (("merged", "PR 4100 merged", None), ("closed", "PR 3354 closed", None), ("not a PR", "PR 9999 landed", "CITE"),
                ("open", "PR 4232 landed", "CITE"), ("unknown", "PR 9998 merged", "UNKNOWN"))
        for name, reason, refusal in rows:
            with self.subTest(row=name):
                fx = Fixture(self.base_with_k7(), head)
                if refusal is None:
                    self.assertClean(fx.check(dropped=["K7=" + reason]))
                else:
                    self.assertRefusals(fx.check(dropped=["K7=" + reason]), [(refusal, None, None)])

    def test_dropped_without_cite_refused_and_a_cited_reason_clears_it(self):
        head = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K1, K2, N3)})
        fx = Fixture(self.base_with_k7(), head)
        ps = fx.check(dropped=["K7=no longer needed"])
        self.assertRefusals(ps, [("CITE", None, None)])
        self.assertIn("K7", ps[0].message)
        self.assertClean(fx.check(dropped=["K7=PR 4100 merged"]))

    def test_dropped_with_open_pr_cite_refused(self):
        head = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K1, K2, N3)})
        self.assertRefusals(Fixture(self.base_with_k7(), head).check(dropped=["K7=PR 4232"]), [("CITE", None, None)])

    def test_five_field_line_id_counts_as_an_item(self):
        base = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K1, K2, N3,
                                                                       "- K5 old five-field line | owner | queued | answer")})
        head = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K1, K2, N3)})
        self.assertRefusals(Fixture(base, head).check(), [("L5", OPEN, None)])

    def test_done_cite_decision_not_a_file_refused(self):
        # A decision cite names a decision file. "the decision was" and an unknown slug name none.
        for line in ("- K7 retire the old check: the decision was made", "- K7 retire the old check: decision no-such-record"):
            with self.subTest(line=line):
                head = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K1, K2, N3),
                                               DONE.replace("/", "__"): sheet("made-up done sheet", K9_DONE, line)})
                fx = Fixture(self.base_with_k7(), head, repo_only={DECISION: DECISION_TEXT})
                self.assertRefusals(fx.check(), [("CITE", DONE, line_no(head[DONE], "- K7"))])

    def test_dropped_decision_not_a_file_refused(self):
        head = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K1, K2, N3)})
        for reason in ("decision was made", "decision no-such-record"):
            with self.subTest(reason=reason):
                fx = Fixture(self.base_with_k7(), head, repo_only={DECISION: DECISION_TEXT})
                self.assertRefusals(fx.check(dropped=["K7=" + reason]), [("CITE", None, None)])

    def test_done_cite_with_real_decision_refused(self):
        # Owner, 23:50 CST Dec 3, 2026: "closed items need proof before closing btw else it'll just close everything it's forgotten
        # or that disagrees with potentially stlae rulings on main". A decision cite, even a real file, no longer proves a done line.
        head = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K1, K2, N3),
                                       DONE.replace("/", "__"): sheet("made-up done sheet", K9_DONE,
                                                                       "- K7 retire the old check: decision " + DECISION_SLUG)})
        fx = Fixture(self.base_with_k7(), head, repo_only={DECISION: DECISION_TEXT})
        self.assertRefusals(fx.check(), [("CITE", DONE, line_no(head[DONE], "- K7"))])

    def test_dropped_id_still_open_refused(self):
        # K1 is open at the base and at the head, so a --dropped for it names an id that is not gone.
        ps = Fixture(clean(), clean()).check(dropped=["K1=owner 18:21 CST Dec 3"])
        self.assertRefusals(ps, [(None, None, None)])
        self.assertIn("K1", ps[0].message)


    def test_unresolved_decision_rev_is_unknown_for_a_dropped_plan_not_no_cite(self):
        # docs/decisions does not resolve at the rev. A decision cite on a done line or on a dropped id proves nothing, so it is CITE
        # whatever the rev. A dropped plan path keeps today's cites, so there the unreadable decision list is UNKNOWN, not "no cite".
        moved = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K1, K2, N3),
                                       DONE.replace("/", "__"): sheet("made-up done sheet", K9_DONE,
                                                                       "- K7 retire the old check: decision " + DECISION_SLUG)})
        base, plan_head = self.absent_plan_case()
        for case, fx, extra, want in (
                ("moved to done", Fixture(self.base_with_k7(), moved, repo_only={DECISION: DECISION_TEXT}), {},
                 [("CITE", DONE, line_no(moved[DONE], "- K7"))]),
                ("dropped plan path", Fixture(base, plan_head, repo_only={DECISION: DECISION_TEXT}),
                 {"dropped": ["ledger/group-plans/plan-b.md=decision " + DECISION_SLUG]}, [("UNKNOWN", None, None)])):
            with self.subTest(case=case):
                ps, starts = started_by(lambda: fx.check(rev="no-such-rev", **extra))
                self.assertEqual(len([s for s in starts if s.startswith("git")]), 1,
                                 "a push must start one git process, got %s" % starts)
                self.assertRefusals(ps, want)

    def test_owner_cite_time_not_on_the_sheet_refused(self):
        # The cite's time and its date must stand on one line of the owner-decisions sheet at the head. 1:00 is on no line; 9:05 is
        # on a line with its date, so a time alone, or a date that is not on its time's line, still refuses.
        head = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K1, K2, N3),
                                       GRIPES.replace("/", "__"): sheet("made-up owner decisions", OWNER_A, OWNER_9)})
        self.assertRefusals(Fixture(self.base_with_k7(), head).check(dropped=["K7=owner 1:00 CST Dec 3"]), [("CITE", None, None)])
        bare = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K1, K2, N3)})
        for name, reason in (("dropped, time alone", "K7=owner 9:05"),
                             ("dropped, date not on the time's line", "K7=owner 9:05 CST Nov 3")):
            with self.subTest(row=name):
                self.assertRefusals(Fixture(self.base_with_k7(), head).check(dropped=[reason]), [("CITE", None, None)])
        for name, line in (("done, time not on the sheet", "- K7 retire the old check: owner 1:00 CST Dec 3"),
                           ("done, time alone", "- K7 retire the old check: owner 9:05"),
                           ("done, date not on the time's line", "- K7 retire the old check: owner 9:05 CST Nov 3")):
            with self.subTest(row=name):
                done = with_files(bare, **{DONE.replace("/", "__"): sheet("made-up done sheet", K9_DONE, line),
                                           GRIPES.replace("/", "__"): sheet("made-up owner decisions", OWNER_A, OWNER_9)})
                self.assertRefusals(Fixture(self.base_with_k7(), done).check(), [("CITE", DONE, line_no(done[DONE], "- K7"))])
        # A year in the cite must match the year on the sheet line. This line's year is 2026, and the cite's is 2019.
        dated = with_files(bare, **{GRIPES.replace("/", "__"): sheet("made-up owner decisions", OWNER_A, OWNER_2350)})
        with self.subTest(row="wrong year, dropped"):
            self.assertRefusals(Fixture(self.base_with_k7(), dated).check(dropped=["K7=owner 23:50 CST Dec 3, 2019"]),
                                [("CITE", None, None)])
        wrong_year_done = with_files(dated, **{DONE.replace("/", "__"): sheet("made-up done sheet", K9_DONE,
                                                                             "- K7 retire the old check: owner 23:50 CST Dec 3, 2019")})
        with self.subTest(row="wrong year, done"):
            self.assertRefusals(Fixture(self.base_with_k7(), wrong_year_done).check(),
                                [("CITE", DONE, line_no(wrong_year_done[DONE], "- K7"))])

    def test_owner_cite_time_on_the_sheet_passes(self):
        head = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K1, K2, N3),
                                       GRIPES.replace("/", "__"): sheet("made-up owner decisions", OWNER_A, OWNER_9)})
        self.assertClean(Fixture(self.base_with_k7(), head).check(dropped=["K7=owner 9:05 CST Dec 3"]))
        # A done entry whose time and date stand on one line of the sheet passes.
        done = with_files(head, **{DONE.replace("/", "__"): sheet("made-up done sheet", K9_DONE,
                                                                  "- K7 retire the old check: owner 9:05 CST Dec 3")})
        self.assertClean(Fixture(self.base_with_k7(), done).check())
        # The sheet pads the hour (09:05); the cite does not. The sheet holds no unpadded hour, so the row cannot pass by chance.
        padded = sheet("made-up owner decisions", OWNER_A, OWNER_0905)
        self.assertIn("09:05 CST Dec 3, 2026", padded.decode("utf-8"), "the sheet must hold the padded hour")
        self.assertNotIn(" 9:05", padded.decode("utf-8"), "the sheet must hold no unpadded hour")
        padded_head = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K1, K2, N3),
                                             GRIPES.replace("/", "__"): padded})
        # A cite with no year matches its sheet line by month and day, and so does a cite with the sheet line's year.
        dated = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K1, K2, N3),
                                       GRIPES.replace("/", "__"): sheet("made-up owner decisions", OWNER_A, OWNER_2350)})
        for row, head_files, reason in (("padded hour", padded_head, "K7=owner 9:05 CST Dec 3"),
                                        ("same year", dated, "K7=owner 23:50 CST Dec 3, 2026"),
                                        ("no year", dated, "K7=owner 23:50 CST Dec 3")):
            with self.subTest(row=row):
                self.assertClean(Fixture(self.base_with_k7(), head_files).check(dropped=[reason]))

    def test_owner_time_remedy_names_the_owner_sheet_and_the_date(self):
        # The remedy for an owner time says that the time and its date must be on the owner-decisions sheet.
        head = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K1, K2, N3),
                                       GRIPES.replace("/", "__"): sheet("made-up owner decisions", OWNER_A, OWNER_9)})
        ps = Fixture(self.base_with_k7(), head).check(dropped=["K7=owner 1:00 CST Dec 3"])
        self.assertRefusals(ps, [("CITE", None, None)])
        self.assertIn("owner-decisions sheet", ps[0].remedy, "the owner-time remedy must name the owner-decisions sheet: %s" % ps[0].remedy)
        self.assertIn("date", ps[0].remedy, "the owner-time remedy must say the date is needed too: %s" % ps[0].remedy)

    def test_l5_remedy_text_is_pinned(self):
        head = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K1, K2, N3)})
        ps = Fixture(self.base_with_k7(), head).check()
        self.assertRefusals(ps, [("L5", OPEN, None)])
        self.assertEqual(ps[0].remedy, L5_REMEDY)

    def test_bom_on_base_open_sheet_does_not_hide_a_dropped_id(self):
        # The base's first line is K7, with a BOM in front of it. The head drops K7, so L5 must still name it.
        base_open = BOM + "\n".join([K7, K1, K2, N3]).encode("utf-8") + b"\n"
        base = with_files(clean(), **{OPEN.replace("/", "__"): base_open})
        head = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K1, K2, N3)})
        ps = Fixture(base, head).check()
        self.assertRefusals(ps, [("L5", OPEN, None)])
        self.assertIn("K7", ps[0].message)


class AppendOnlyTests(LedgerCase):
    def assertRefusedOnlyAt(self, problems, path):
        self.assertTrue(problems, "expected a refusal at %s, got none" % path)
        self.assertTrue(all(p.path == path for p in problems), "expected refusals only at %s, got %s" % (path, describe(problems)))
        for p in problems:
            self.assertTrue(p.remedy, "%s prints no remedy" % p.rule)

    def test_deleted_done_sheet_refused(self):
        head = dict(clean())
        del head[DONE]
        self.assertRefusedOnlyAt(Fixture(clean(), head).check(), DONE)

    def test_deleted_owner_decisions_sheet_refused(self):
        head = dict(clean())
        del head[GRIPES]
        self.assertRefusedOnlyAt(Fixture(clean(), head).check(), GRIPES)

    def test_deleted_owner_line_refused(self):
        base = with_files(clean(), **{GRIPES.replace("/", "__"): sheet("made-up owner decisions", OWNER_A, OWNER_B)})
        head = with_files(clean(), **{GRIPES.replace("/", "__"): sheet("made-up owner decisions", OWNER_B)})
        self.assertRefusedOnlyAt(Fixture(base, head).check(), GRIPES)

    def test_deleted_done_line_refused(self):
        # A deleted line is refused whatever it starts with. `#3354 closed` starts with # but is no heading, so it is judged.
        for gone in (K6_DONE, "#3354 closed"):
            with self.subTest(gone=gone):
                base = with_files(clean(), **{DONE.replace("/", "__"): sheet("made-up done sheet", K9_DONE, gone)})
                head = with_files(clean(), **{DONE.replace("/", "__"): sheet("made-up done sheet", K9_DONE)})
                self.assertRefusedOnlyAt(Fixture(base, head).check(), DONE)

    def test_done_line_shortened_in_place_refused(self):
        # A done line may grow in place. Shortened, its head line no longer starts with the whole base line, so L6 refuses it.
        # The shortened line is also a new entry with no cite, so CITE may refuse it at the same line. This case pins the L6 one.
        head = with_files(clean(), **{DONE.replace("/", "__"): sheet("made-up done sheet", "- K9 shipped the thing")})
        ps = Fixture(clean(), head).check()
        self.assertEqual([(p.path, p.line) for p in ps if p.rule == "L6"], [(DONE, line_no(head[DONE], "- K9"))],
                         "the shortened line must refuse as L6: %s" % describe(ps))
        self.assertTrue(all(p.rule in ("L6", "CITE") for p in ps), "only L6, or CITE for lacking proof, may refuse: %s" % describe(ps))

    def test_done_line_first_words_changed_refused(self):
        # The head line is longer, but its first words differ from the base line's, so it does not start with the base line.
        head = with_files(clean(), **{DONE.replace("/", "__"): sheet("made-up done sheet",
                                                                     "- K9 finished another thing: PR 4100 merged 2026-12-01")})
        self.assertRefusals(Fixture(clean(), head).check(), [("L6", DONE, line_no(head[DONE], "- K9"))])

    def test_bom_on_done_or_owner_sheet_gives_no_l6_problem(self):
        # A byte order mark is not content: a sheet with one and a sheet without one hold the same line.
        for rel, line in ((DONE, K9_DONE), (GRIPES, OWNER_A)):
            bare = (line + "\n").encode("utf-8")
            for case, base_bytes, head_bytes in (("bom in base", BOM + bare, bare), ("bom in head", bare, BOM + bare)):
                with self.subTest(sheet=rel, case=case):
                    base = with_files(clean(), **{rel.replace("/", "__"): base_bytes})
                    head = with_files(clean(), **{rel.replace("/", "__"): head_bytes})
                    self.assertClean(Fixture(base, head).check())

    def test_reworded_done_sheet_title_passes(self):
        # A heading line is exempt from L6, so a title may be reworded.
        head = with_files(clean(), **{DONE.replace("/", "__"): sheet("renamed done sheet", K9_DONE)})
        self.assertClean(Fixture(clean(), head).check())

    def test_reworded_owner_decisions_heading_passes(self):
        base = with_files(clean(), **{GRIPES.replace("/", "__"): sheet("made-up owner decisions", "## Owner words", OWNER_A)})
        head = with_files(clean(), **{GRIPES.replace("/", "__"): sheet("made-up owner decisions", "## Decisions", OWNER_A)})
        self.assertClean(Fixture(base, head).check())

    def test_changed_non_heading_owner_line_refused(self):
        base = with_files(clean(), **{GRIPES.replace("/", "__"): sheet("made-up owner decisions", OWNER_A)})
        head = with_files(clean(), **{GRIPES.replace("/", "__"): sheet("made-up owner decisions",
                                                                       'Owner, 18:21 CST Dec 3: "rejected".')})
        self.assertRefusals(Fixture(base, head).check(), [("L6", GRIPES, None)])

    def test_absent_base_plan_refused(self):
        base, head = self.absent_plan_case()
        self.assertRefusedOnlyAt(Fixture(base, head).check(), PLAN_B)

    def test_absent_base_plan_with_named_drop_passes(self):
        base, head = self.absent_plan_case()
        self.assertClean(Fixture(base, head).check(dropped=["ledger/group-plans/plan-b.md=owner 18:21 CST Dec 3"]))

    def test_absent_base_plan_dropped_without_cite_refused(self):
        base, head = self.absent_plan_case()
        self.assertRefusals(Fixture(base, head).check(dropped=["ledger/group-plans/plan-b.md=no reason"]),
                            [("CITE", PLAN_B, None)])


class HandoffTests(LedgerCase):
    def handoff_case(self, records, handoff_lines=(HANDOFF_PLAN,), name="sess-1.jsonl"):
        """A fixture whose config dir holds the session handoff and its transcript. The config dir stays set until the
        case ends, so a second check (the remedy's) reads the same transcript."""
        fx = Fixture(clean(), clean())
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        config = stack.enter_context(_test_temp.isolated_config(RUN))
        handoff = os.path.join(config, "handoffs", "sess-1.md")
        os.makedirs(os.path.dirname(handoff), exist_ok=True)
        self.write_handoff(handoff, handoff_lines)
        transcript = os.path.join(config, "projects", "made-up", name)
        os.makedirs(os.path.dirname(transcript), exist_ok=True)
        with open(transcript, "w", encoding="utf-8") as handle:
            for rec in records(fx.path(PLAN_A)):
                handle.write(json.dumps(rec) + "\n")
        return fx, handoff

    @staticmethod
    def write_handoff(path, lines):
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("# session handoff\n\n" + "".join(line + "\n" for line in lines))

    def test_read_before_the_boundary_refused_and_dropping_the_pointer_clears_it(self):
        fx, handoff = self.handoff_case(lambda plan: [read_rec(plan), BOUNDARY])
        ps = fx.check(handoff=handoff)
        self.assertRefusals(ps, [("HANDOFF", handoff, 3)])
        self.assertIn("read it", ps[0].remedy)
        self.assertIn("drop the pointer", ps[0].remedy)
        self.write_handoff(handoff, ())
        self.assertClean(fx.check(handoff=handoff))

    def test_read_after_the_boundary_passes(self):
        fx, handoff = self.handoff_case(lambda plan: [BOUNDARY, read_rec(plan)])
        self.assertClean(fx.check(handoff=handoff))

    def test_read_with_no_boundary_passes(self):
        fx, handoff = self.handoff_case(lambda plan: [read_rec(plan)])
        self.assertClean(fx.check(handoff=handoff))

    def test_pointer_never_read_refused(self):
        fx, handoff = self.handoff_case(lambda plan: [])
        self.assertRefusals(fx.check(handoff=handoff), [("HANDOFF", handoff, 3)])

    def test_bash_cat_after_the_boundary_is_not_a_read(self):
        fx, handoff = self.handoff_case(lambda plan: [BOUNDARY, bash_rec("cat " + plan)])
        self.assertRefusals(fx.check(handoff=handoff), [("HANDOFF", handoff, 3)])

    def test_backslash_read_path_matches(self):
        fx, handoff = self.handoff_case(lambda plan: [BOUNDARY, read_rec(plan.replace("/", "\\"))])
        self.assertClean(fx.check(handoff=handoff))

    def test_quoted_boundary_is_not_a_boundary(self):
        fx, handoff = self.handoff_case(
            lambda plan: [read_rec(plan), text_rec("assistant", "compact_boundary is a system record")])
        self.assertClean(fx.check(handoff=handoff))

    def test_quoted_plan_name_is_not_a_read(self):
        fx, handoff = self.handoff_case(lambda plan: [text_rec("user", "ledger/group-plans/plan-a.md")])
        self.assertRefusals(fx.check(handoff=handoff), [("HANDOFF", handoff, 3)])

    def test_transcript_of_another_session_refused(self):
        # The pointer is read only in another session's transcript. This session's own transcript holds no read.
        fx, handoff = self.handoff_case(lambda plan: [BOUNDARY, read_rec(plan)], name="other-session.jsonl")
        other = os.path.join(os.path.dirname(os.path.dirname(handoff)), "projects", "made-up", "other-session.jsonl")
        ps = fx.check(handoff=handoff, transcript=other)
        self.assertTrue(ps, "a transcript named for another session satisfied the handoff pointer")
        self.assertTrue(all(p.path == handoff for p in ps), "refusals must name the handoff: %s" % describe(ps))

    def test_transcript_named_for_this_session_passes(self):
        fx, handoff = self.handoff_case(lambda plan: [BOUNDARY, read_rec(plan)])
        own = os.path.join(os.path.dirname(os.path.dirname(handoff)), "projects", "made-up", "sess-1.jsonl")
        self.assertClean(fx.check(handoff=handoff, transcript=own))


    def test_unreadable_handoff_is_unknown(self):
        fx = Fixture(clean(), clean())
        handoff = os.path.join(fx.folder, "no-such-handoff.md")
        self.assertRefusals(fx.check(handoff=handoff), [("UNKNOWN", handoff, None)])

    def test_unreadable_transcript_is_unknown(self):
        fx, handoff = self.handoff_case(lambda plan: [BOUNDARY, read_rec(plan)])
        transcript = os.path.join(os.path.dirname(os.path.dirname(handoff)), "projects", "made-up", "sess-1.jsonl")
        os.remove(transcript)  # named for this session, but gone: the read cannot run
        self.assertRefusals(fx.check(handoff=handoff, transcript=transcript), [("UNKNOWN", handoff, None)])


def read_rec(path):
    return {"type": "assistant", "message": {"role": "assistant", "content": [
        {"type": "tool_use", "id": "t-read", "name": "Read", "input": {"file_path": path}}]}}


def bash_rec(command):
    return {"type": "assistant", "message": {"role": "assistant", "content": [
        {"type": "tool_use", "id": "t-bash", "name": "Bash", "input": {"command": command}}]}}


def text_rec(role, text):
    return {"type": role, "message": {"role": role, "content": [{"type": "text", "text": text}]}}


BOUNDARY = {"type": "system", "subtype": "compact_boundary", "content": "Conversation compacted"}


class CostTests(LedgerCase):
    def assertOneGitAndOneRead(self, starts):
        """One git process and one merge-tool read. The REST reads (gh) are counted apart, by the tests that name them."""
        git_starts = [s for s in starts if s.startswith("git")]
        self.assertEqual(len(git_starts), 1, "a push must start exactly one git process, got %s" % starts)
        rest = [s for s in starts if not s.startswith("git") and not s.startswith("gh")]
        self.assertEqual(len(rest), 1, "a push must start one merge-tool read, got %s" % starts)

    def test_clean_push_starts_one_git_and_reads_the_merge_tool_once(self):
        fx = Fixture(clean(), clean())
        ps, starts = started_by(fx.check)
        self.assertClean(ps)
        self.assertOneGitAndOneRead(starts)
        self.assertEqual(merge_reads(fx.repo), ["--reviewed --json"], "the merge tool is read once, with --reviewed --json")
        self.assertEqual(self.prs.reads(), [], "a push with no new cite reads no pull request")

    def test_decision_cite_read_joins_the_one_git_process(self):
        # A dropped plan path with a decision cite keeps today's cites: its decision file is read in the same git batch.
        base, head = self.absent_plan_case()
        fx = Fixture(base, head, repo_only={DECISION: DECISION_TEXT})
        ps, starts = started_by(lambda: fx.check(dropped=["ledger/group-plans/plan-b.md=decision " + DECISION_SLUG]))
        self.assertClean(ps)
        self.assertOneGitAndOneRead(starts)

    def test_each_new_cited_pr_is_read_once_and_old_cites_are_not_read(self):
        # K7 moves to done with one cited PR. Two more new entries cite that PR again and a second one. The base line cites a third: no read of it.
        head = with_files(clean(), **{OPEN.replace("/", "__"): sheet("made-up open sheet", K1, K2, N3),
                                       DONE.replace("/", "__"): sheet("made-up done sheet", K9_DONE,
                                                                       "- K7 retire the old check: PR 3354 closed 2026-12-02",
                                                                       "- K11 second new entry: PR 3354 closed 2026-12-02",
                                                                       "- K12 third new entry: PR 4101 merged 2026-12-02")})
        ps, starts = started_by(Fixture(self.base_with_k7(), head).check)
        self.assertClean(ps)
        self.assertEqual(sorted(self.prs.reads()), [3354, 4101], "one REST read per distinct new cited PR, none for old cites")
        self.assertEqual(len([s for s in starts if s.startswith("gh")]), 2, "the REST reads start one gh process each, got %s" % starts)

    def test_more_new_prs_than_the_read_cap_or_budget_leave_the_rest_unknown(self):
        # 30 new entries cite 30 merged PRs. Past the read cap, or past the time budget, a PR is not read and refuses as UNKNOWN;
        # it never passes unread. The cap row reads the 5 lowest numbers. The budget row: the budget is 25 seconds and the clock
        # moves 10 a call, so the deadline is 25 and two reads start, each cut to 5 seconds. Each row has its own stand-in log.
        numbers = list(range(5000, 5030))
        lines = ["- D%d shipped the %d thing: PR %d merged 2026-12-02" % (i, i, n) for i, n in enumerate(numbers, 1)]
        head = with_files(clean(), **{DONE.replace("/", "__"): sheet("made-up done sheet", K9_DONE, *lines)})
        reread_check = importlib.import_module("reread_check")
        precompact_handoff = importlib.import_module("precompact_handoff")
        with self.subTest(row="cap"):
            self.assertLess(5, len(numbers), "the cap must sit below the cited PRs")
            self.prs = use_pr_stand_in(self)
            self.prs.set_repos({"claude-settings": {str(n): "MERGED" for n in numbers}})
            with mock.patch.object(CHECK, "PR_READ_MAX", 5, create=True):
                ps = Fixture(clean(), head).check()
            self.assertEqual(set(self.prs.reads()), set(numbers[:5]), "the cap reads the 5 lowest numbers, and no more")
            self.assertRefusals(ps, [("UNKNOWN", None, None)])
            for n in numbers[:5]:
                self.assertNotIn(str(n), ps[0].message, "a PR the cap read is named as unread: %s" % ps[0].message)
            for n in numbers[5:]:
                self.assertIn(str(n), ps[0].message, "a PR past the cap is not named as unread: %s" % ps[0].message)
        with self.subTest(row="budget"):
            self.assertLess(2, len(numbers), "the budget must reach fewer reads than there are cited PRs")
            self.prs = use_pr_stand_in(self)
            self.prs.set_repos({"claude-settings": {str(n): "MERGED" for n in numbers}})
            clock = StepClock()  # one count for both modules: the deadline is set in one, each read is checked in the other
            with mock.patch.object(CHECK, "PR_READ_BUDGET", 25, create=True), \
                    mock.patch.object(reread_check, "time", clock), mock.patch.object(precompact_handoff, "time", clock):
                ps = Fixture(clean(), head).check()
            reads = self.prs.reads()
            self.assertEqual(len(reads), 2, "the 25-second budget starts two reads, each with 5 seconds left: got %s" % reads)
            self.assertRefusals(ps, [("UNKNOWN", None, None)])
            unread = [n for n in numbers if str(n) in ps[0].message]
            self.assertEqual(len(unread), 28, "the 28 PRs past the budget must be named as unread: %s" % ps[0].message)
            self.assertFalse(set(reads) & set(unread), "a read ran past the budget: %s" % reads)


PUSH_TIME = "2026-12-04T10:00:00-06:00"  # the push's clock: bin/push-ledger stamps its marker from LOCAL_TIME_NOW


def state_files(cfg):
    """Every file under the config folder's state folder, found by a walk. Empty when the folder is absent."""
    return [os.path.join(d, name) for d, _, names in os.walk(os.path.join(cfg, "state")) for name in names]


def _flatten(value):
    if isinstance(value, dict):
        for item in value.values():
            yield from _flatten(item)
    elif isinstance(value, list):
        for item in value:
            yield from _flatten(item)
    else:
        yield value


def _same_instant(value, when):
    if isinstance(value, bool):
        return False
    if isinstance(value, (int, float)):  # epoch seconds
        return abs(value - datetime.datetime.fromisoformat(when).timestamp()) < 1
    if isinstance(value, str):
        try:
            return datetime.datetime.fromisoformat(value) == datetime.datetime.fromisoformat(when)
        except ValueError:
            return False
    return False


def marker_holds(path, folder, when):
    """True when a marker file holds the ledger folder and the push time. A string in it (a JSON value, or the raw text
    of a plain file) must name the folder, and the time must sit in it as an ISO-8601 string, or as epoch seconds."""
    with open(path, "rb") as handle:
        raw = handle.read().decode("utf-8", "replace")
    try:
        values = list(_flatten(json.loads(raw)))
    except ValueError:
        values = [raw]
    want = os.path.normcase(os.path.normpath(folder))
    named = any(want in os.path.normcase(os.path.normpath(v)) for v in values if isinstance(v, str))
    stamped = when in raw or any(_same_instant(v, when) for v in values)
    return named and stamped


class CliTests(LedgerCase):
    def cli(self, head, push, extra=(), refuse_push=False):
        fx = Fixture(clean(), head)
        origin = fresh("origin")
        self.cfg = fresh("cfg")  # the config folder: the marker goes under its state folder, never the real one
        git(origin, "init", "-q", "--bare")
        git(fx.repo, "remote", "add", "origin", origin)
        git(fx.repo, "push", "-q", "origin", "HEAD:refs/heads/ledger/sim-manager")
        if refuse_push:  # after the setup push above: the origin refuses every push that the command makes
            hook = os.path.join(origin, "hooks", "pre-receive")
            with open(hook, "wb") as handle:  # raw bytes: LF endings, no text-mode translation
                handle.write(b"#!/bin/sh\nexit 1\n")
            os.chmod(hook, 0o755)  # Linux git skips a hook that is not executable
        before = git(origin, "rev-parse", "refs/heads/ledger/sim-manager")
        argv = [sys.executable, CLI, fx.repo, "checked push test", "--folder", fx.folder, *extra]
        if push:
            argv.append("--push")
        env = dict(os.environ, CLAUDE_CONFIG_DIR=self.cfg, LOCAL_TIME_NOW=PUSH_TIME)
        done = subprocess.run(argv, capture_output=True, env=env)
        after = git(origin, "rev-parse", "refs/heads/ledger/sim-manager")
        return done, before, after, origin, fx

    def test_refusal_without_push_prints_rule_file_and_remedy_and_pushes_nothing(self):
        head = with_files(clean(), **{"ledger/notes.txt": b"scratch\n"})
        done, before, after, _, _ = self.cli(head, push=False)
        out = (done.stdout + done.stderr).decode("utf-8", "replace")
        self.assertNotEqual(done.returncode, 0, "a refused ledger must exit non-zero, got %d" % done.returncode)
        self.assertIn("L1", out, "the refusal must name its rule: %s" % out)
        self.assertIn("ledger/notes.txt", out, "the refusal must name its file: %s" % out)
        self.assertIn("remedy", out, "the refusal must print a remedy: %s" % out)
        self.assertEqual(after, before, "a refused push must not move the branch")

    def test_refused_push_leaves_origin_unchanged(self):
        head = with_files(clean(), **{"ledger/notes.txt": b"scratch\n"})
        done, before, after, _, _ = self.cli(head, push=True)
        self.assertNotEqual(done.returncode, 0, "a refused push must exit non-zero, got %d" % done.returncode)
        self.assertEqual(after, before, "a refused push must not move the branch")
        self.assertEqual(state_files(self.cfg), [], "a refused push must write no file under the state folder")

    def test_clean_push_advances_origin_on_top_of_its_base(self):
        done, before, after, origin, fx = self.cli(clean(), push=True)
        self.assertEqual(done.returncode, 0, "a clean push must exit 0: %s" % (done.stdout + done.stderr).decode("utf-8", "replace"))
        self.assertNotEqual(after, before, "a clean push must advance the branch")
        self.assertEqual(git(origin, "rev-parse", after + "^"), before, "the new commit must sit on the base")
        markers = state_files(self.cfg)
        self.assertEqual(len(markers), 1, "a clean push must write one marker under the state folder: %r" % markers)
        self.assertTrue(marker_holds(markers[0], fx.folder, PUSH_TIME),
                        "the marker must hold the ledger folder and the push time")

    def test_clean_push_with_handoff_writes_marker(self):
        handoff = os.path.join(fresh("handoff"), "session.md")
        write_files(os.path.dirname(handoff), {"session.md": b"# Handoff\n\nNo plan named here.\n"})
        done, before, after, origin, fx = self.cli(clean(), push=True, extra=["--handoff", handoff])
        out = (done.stdout + done.stderr).decode("utf-8", "replace")
        self.assertEqual(done.returncode, 0, "a clean push with --handoff must exit 0: %s" % out)
        self.assertNotEqual(after, before, "a clean push with --handoff must advance the branch")
        markers = state_files(self.cfg)
        self.assertEqual(len(markers), 1, "a clean push with --handoff must write one marker: %r" % markers)
        self.assertTrue(marker_holds(markers[0], fx.folder, PUSH_TIME),
                        "the marker must hold the ledger folder and the push time")

    def test_folder_without_readme_exits_as_a_refusal_not_a_crash(self):
        head = dict(clean())
        del head["README.md"]
        done, before, after, _, _ = self.cli(head, push=False)
        out = (done.stdout + done.stderr).decode("utf-8", "replace")
        self.assertNotEqual(done.returncode, 0, "a folder with no README.md must exit non-zero, got %d" % done.returncode)
        self.assertNotIn("Traceback", out, "a folder with no README.md must refuse in the check, not crash: %s" % out)
        self.assertIn("README.md", out, "the refusal must name README.md: %s" % out)

    def test_preview_prune_deletes_nothing_and_prints_would_delete(self):
        head = dict(clean())
        head["ledger/group-plans/plan-b.md"] = b"# plan b\n"
        done, before, after, _, fx = self.cli(head, push=False, extra=["--prune"])
        out = (done.stdout + done.stderr).decode("utf-8", "replace")
        self.assertEqual(done.returncode, 0, "a preview of a clean ledger must exit 0: %s" % out)
        self.assertIn("would delete", out, "a preview must print the plan it would delete: %s" % out)
        self.assertIn("plan-b.md", out, "a preview must name the plan it would delete: %s" % out)
        self.assertTrue(os.path.exists(fx.path(PLAN_B)), "a preview deleted the unnamed plan")
        self.assertEqual(after, before, "a preview must not move the branch")

    def test_refused_push_with_prune_leaves_the_plan(self):
        head = dict(clean())
        head["ledger/group-plans/plan-b.md"] = b"# plan b\n"
        done, before, after, _, fx = self.cli(head, push=True, extra=["--prune"], refuse_push=True)
        out = (done.stdout + done.stderr).decode("utf-8", "replace")
        self.assertNotEqual(done.returncode, 0, "the remote refused the push, so the run must exit non-zero: %s" % out)
        self.assertEqual(after, before, "a refused push must not move the branch")
        self.assertTrue(os.path.exists(fx.path(PLAN_B)), "a push the remote refused deleted the unnamed plan")
        self.assertEqual(state_files(self.cfg), [], "a push the remote refused must write no file under the state folder")

    def test_clean_push_with_prune_removes_the_plan(self):
        head = dict(clean())
        head["ledger/group-plans/plan-b.md"] = b"# plan b\n"
        done, before, after, origin, fx = self.cli(head, push=True, extra=["--prune"])
        out = (done.stdout + done.stderr).decode("utf-8", "replace")
        self.assertEqual(done.returncode, 0, "a clean push must exit 0: %s" % out)
        self.assertNotEqual(after, before, "a clean push must advance the branch")
        self.assertFalse(os.path.exists(fx.path(PLAN_B)), "a clean push left the pruned plan on disk")
        pushed = git(origin, "ls-tree", "-r", "--name-only", after).split("\n")
        self.assertNotIn(PLAN_B, pushed, "the pushed tree holds the pruned plan, which --prune must leave out")
        self.assertIn(PLAN_A, pushed, "the pushed tree lost a named plan")

    def test_push_branch_is_built_from_the_ledger_ref_prefix(self):
        # One home for the ledger ref's name: BRANCH is built from ruling_home.LEDGER_REF_PREFIX, never a copy of it.
        # The Python parser reads the assignment, so no text scan of the tool's source is needed.
        with open(os.path.join(ROOT, "bin", "push-ledger"), encoding="utf-8") as handle:
            tree = ast.parse(handle.read())
        values = [node.value for node in tree.body if isinstance(node, ast.Assign)
                  and any(isinstance(target, ast.Name) and target.id == "BRANCH" for target in node.targets)]
        self.assertEqual(len(values), 1, "bin/push-ledger must assign BRANCH once")
        used = {node.id for node in ast.walk(values[0]) if isinstance(node, ast.Name)}
        used |= {node.attr for node in ast.walk(values[0]) if isinstance(node, ast.Attribute)}
        self.assertIn("LEDGER_REF_PREFIX", used,
                      "BRANCH is a copy of the ledger ref name, not built from LEDGER_REF_PREFIX")


if __name__ == "__main__":
    argv = sys.argv[1:]
    for flag in ("--stand-in", "--stand-in-cli"):
        if flag in argv:
            at = argv.index(flag)
            if flag == "--stand-in":
                STAND_IN = argv[at + 1]
            else:
                STAND_IN_CLI = argv[at + 1]
            del argv[at:at + 2]
    unittest.main(argv=[sys.argv[0]] + argv)
