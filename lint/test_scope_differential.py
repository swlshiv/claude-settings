"""The head-versus-base differential over the scope script's flags (decision D2, approved: "a head-versus-base differential over
`git ls-files`, no stored list, exists before the first derive PR merges").

What it runs. The base is a commit (env SCOPE_DIFF_BASE, required). Its .github/scripts/ci-scope.sh is the oracle. The head is the checkout
this file sits in (or the commit in env SCOPE_DIFF_HEAD). For each path of either tree, and for each new-file probe, both scripts run with
SCOPE_FILES=<that path> and their output lines are compared. No expected flag is stored: the base script says what each flag is.

What a difference means.
- A flag true on the base and not true on the head is a narrowing. It fails unless a Scope-narrow trailer names it (F1). A suite the base
  picks and the head drops is a narrowing too: it fails unless a Scope-drop-suite trailer names it (F1, DiffModeLeg).
- A trailer must also prove its narrowing (F3): the steps it names exist in the head
  checks.yml and are gated on the dropped flag, no suite that the selector (hooks/mutate_guard.py --tests-for) picks for the path runs in a
  step gated on that flag, and a path that matches .github/guard-inputs.txt may not lose `guard`.
- A trailer that matches no narrowing, or does not parse, prints a warning and does not fail (F7).
- A flag true on the head and not on the base is a widening. It is counted and printed, and it does not fail.
- Each non-flag output (NON_FLAG_OUTPUTS) must be equal on both sides (F6), unless a `Scope-output: <output> <base> -> <head> -- <reason>`
  trailer names that output and exactly those two values. It clears no narrowing and no suite drop.
- A run that exits non-zero or writes no output on the head fails (F4). An unreadable base fails, and never skips (F5).

Limits. In SCOPE_FILES mode `suites` is always `all` (the script sets it only for a diff), and the guard-inputs pass and the records-only
skip do not run, so this differential cannot see their flags. DiffModeLeg covers them: it runs both scripts on a commit range, with the event
and the env each branch reads. Non-flag checks see only what that mode writes. A queue group of several pull requests puts all their trailers
in one range, so one pull request's trailer can cover another's narrowing or output change: the trailer is read from the whole range, not from one commit.

Skip rule. The differential skips, and says why, when the scope inputs match on both sides: the script, the files it reads (SKIP_LIST), the
selector it runs for F3, and this file. A skipped case still counts as a case (zero-cases-fail). DiffModeLeg never skips: its green control
(base and head the same) must be a real run. The list is a named copy of what the script reads; ScopeInputs.test_skip_list_names_each_file_the_script_reads
keeps it equal.

Run folders: every fixture is made under the run folder of lint/_test_temp.py, which the teardown removes. No fixture is committed.
"""
import ast
import collections
import concurrent.futures
import contextlib
import fnmatch
import functools
import io
import os
import posixpath
import re
import shutil
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(REPO, "hooks"))
import _test_git  # noqa: E402,F401  test-run signing opt-out (lint/_test_git.py)
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (lint/_test_temp.py)
import _nowindow  # noqa: E402  the one home of a no-window child start (hooks/_nowindow.py)
import tree_export  # noqa: E402  the one home of a commit's export, and the name of its manifest (hooks/tree_export.py)
import workflow_steps as ws  # noqa: E402  the one home of the workflow step parser (lint/workflow_steps.py)
import test_ci_scope as scope  # noqa: E402  the one home of a scope run: scope.run makes the commits, the gh stub and the rules fixtures
import test_green_head as green_reader  # noqa: E402  the one home of a checks run as the runs read lists it (checks_run)

SCRIPT = ".github/scripts/ci-scope.sh"
WORKFLOW = ".github/workflows/checks.yml"
GUARD_INPUTS = ".github/guard-inputs.txt"
SELECTOR = "hooks/mutate_guard.py"
NOWINDOW = "hooks/_nowindow.py"  # the inline Python block imports it (block_reads), and it runs the selector under the hang stop
THIS_FILE = "lint/test_scope_differential.py"
# QUEUE_SCOPE's draft_proven read runs this file (`bash "$(dirname "$0")/../../.github/scripts/green-head.sh"`, the queued_ready branch).
GREEN_HEAD = ".github/scripts/green-head.sh"
# The records-only skip runs this file on a delta with code files (`python3 "$(dirname "$0")/../../lint/comment_only.py"`).
COMMENT_ONLY = "lint/comment_only.py"
# The files the script reads in SCOPE_FILES mode (guard-inputs.txt is read only by a diff run, and the skip rule keeps it anyway).
SCOPE_INPUTS = ("hooks/guard-set.txt", "landed-dirs.txt", "lint/layout.json", GUARD_INPUTS)
# The script runs this file on every run for its stage answers (`bash "$root/actions/queue-scope/queue-scope.sh" stage`).
# FIXTURE_FILES copies it, so a fixture runs this file and not the script's no-sibling answers.
QUEUE_SCOPE = "actions/queue-scope/queue-scope.sh"
# A file the block loads through an import, not by a name in its code: NOWINDOW's load_verdict loads bin/verdict when
# VERDICT_HANG_SECONDS is in the environment (hang_seconds_default). Each entry names the module that loads it.
LOADED_BY_IMPORT = {"bin/verdict": NOWINDOW}
# The deriver the script runs for a draft or queue pick (`python3 -I "$deriver" "$root/.github/workflows/checks.yml" ...`), and the workflow
# it reads, which set the derived flags of each picked suite.
DERIVER = "lint/workflow_steps.py"
CHECKS_WORKFLOW = ".github/workflows/checks.yml"
# The skip list: the script, the files it runs, its inputs, the selector F3 runs, the files its inline block imports or loads, and this
# file. A change to any of them runs the differential. The selector's own imports are not listed: ci-scope.sh sets suites=all for any
# diff that touches them and never runs the block then (its selector_changed arm).
SKIP_LIST = (SCRIPT, GREEN_HEAD, QUEUE_SCOPE, COMMENT_ONLY, DERIVER, CHECKS_WORKFLOW) + SCOPE_INPUTS + (SELECTOR, NOWINDOW, THIS_FILE) + tuple(LOADED_BY_IMPORT)
# Names the script reads or names that the skip list leaves out, each with its reason (ScopeInputs.test_skip_list_names_each_file_the_script_reads).
NOT_TAKEN = {
    "hooks/precompact_handoff.py": "named in a comparison (`$f != hooks/precompact_handoff.py`), never read",
    "hooks/decision_watch.py": "named in a comparison (`$f != hooks/decision_watch.py`), never read",
}
# Outputs that are not flags: each must be equal on both sides. `suites` is compared as a list (compare_outputs), not here.
NON_FLAG_OUTPUTS = ("pr_full", "draft_unqueued", "queued_ready", "draft_proven", "records_only_skip", "skip_comment_delta",
                    "records_only_short_run", "mutation_report")
# The paths the sample case runs: real paths of each arm family the script's case table names. No flag is written here.
SAMPLE_PATHS = ("bin/ci-job", "bin/verdict", "bin/sim-test", "hooks/guard.py", "hooks/guard-set.txt", "hooks/mutate_shared.py",
                "hooks/config_watch.py", "lint/test_ci_scope.py", "lint/zz-scope-probe.py", "merge/merge.py", "settings.json",
                "landed-dirs.txt", "docs/decisions/scope-queue-steps.md", "README.md", "agents/builder.md", "skills/ios-apps/SKILL.md",
                ".github/workflows/checks.yml", "janitor/sweep.py", "output-styles/shiv-stylisms.md")
RUN_TIMEOUT = 120  # seconds for one script run; a run takes about 0.1 s
PROBE_NAME = "zz-scope-probe"

RUN_DIR = None


def setUpModule():
    global RUN_DIR
    RUN_DIR = _test_temp.run_folder()
    scope.setUpModule()  # test_ci_scope.run makes its scratch repos under its own run folder (the precedent: test_all_jobs_passed)


def tearDownModule():
    scope.tearDownModule()
    _test_temp.rmtree_quiet(RUN_DIR)


def git_env():
    return {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid", "GIT_COMMITTER_NAME": "t",
            "GIT_COMMITTER_EMAIL": "t@example.invalid"}


def git(folder, *args, check=True):
    """One git call in `folder` (`git -C`). A failed call raises when check is set, with git's own words."""
    done = _nowindow.run(["git", "-C", folder, *args], capture_output=True, timeout=600,
                         env={**os.environ, **git_env()})
    if check and done.returncode != 0:
        raise RuntimeError("git %s failed in %s: %s" % (" ".join(args), folder, done.stderr.decode("utf-8", "replace").strip()))
    return done


def git_source():
    """The repository whose commits a base or head names (env SCOPE_DIFF_GIT). A red run's copy has no .git, so the run names the checkout."""
    return os.environ.get("SCOPE_DIFF_GIT") or REPO


def make_fixture(dest):
    """A git repository at `dest` with one empty commit: what the script needs to run `git diff` against HEAD."""
    os.makedirs(dest, exist_ok=True)
    git(dest, "init", "-q")
    git(dest, "-c", "commit.gpgsign=false", "commit", "-q", "--allow-empty", "-m", "fixture")
    return dest


def new_folder(name):
    folder = os.path.join(RUN_DIR, name)
    os.makedirs(folder, exist_ok=True)
    return folder


def export_commit(sha, dest):
    """The tree of commit `sha` in the git source, exported into `dest` (hooks/tree_export.py). -> the repo paths it lists, or raises
    AssertionError with the F5 reason when the export fails."""
    why = tree_export.export_tree(git_source(), sha, dest)
    if why:
        raise AssertionError("F5 the base commit %s cannot be exported (%s): the oracle is unread, so the result is unknown" % (sha, why))
    with open(os.path.join(dest, tree_export.MANIFEST), encoding="utf-8", newline="") as f:
        paths = [p for p in f.read().split("\n") if p and p != tree_export.MANIFEST]
    os.remove(os.path.join(dest, tree_export.MANIFEST))
    return sorted(set(paths))


def checkout_paths(root):
    """The repo paths of the checkout at `root`: git's index when it has a .git, else the export manifest (a red run's copy has none)."""
    if os.path.lexists(os.path.join(root, ".git")):
        done = _nowindow.run(["git", "-C", root, "ls-files", "-z", "--cached"], capture_output=True, timeout=600)
        if done.returncode != 0:
            raise AssertionError("F5 git cannot list the checkout at %s: %s" % (root, done.stderr.decode("utf-8", "replace").strip()))
        names = done.stdout.decode("utf-8", "surrogateescape").split("\0")
    else:
        with open(os.path.join(root, tree_export.MANIFEST), encoding="utf-8", newline="") as f:
            names = f.read().split("\n")
    return sorted({n for n in names if n and n != tree_export.MANIFEST})


def copy_files(root, rels, dest):
    """Copy each listed file of `root` into `dest`, keeping its mode. A listed file the checkout lacks is left out."""
    for rel in rels:
        src = os.path.join(root, *rel.split("/"))
        if not os.path.isfile(src):
            continue
        target = os.path.join(dest, *rel.split("/"))
        os.makedirs(os.path.dirname(target), exist_ok=True)
        shutil.copy2(src, target)
    return dest


def read_side(folder, rel):
    try:
        with open(os.path.join(folder, *rel.split("/")), "rb") as f:
            return f.read()
    except OSError:
        return None


def inputs_differ(base_dir, head_dir):
    """True when a file of SKIP_LIST differs between the two sides, or is missing on one of them. The skip rule's one read."""
    return [rel for rel in SKIP_LIST if read_side(base_dir, rel) != read_side(head_dir, rel)]


def probe_paths(paths):
    """One `<dir>/zz-scope-probe<ext>` per directory and extension pair of `paths`: a new file the tree does not hold yet."""
    pairs = set()
    for path in paths:
        folder, name = posixpath.split(path)
        pairs.add((folder, posixpath.splitext(name)[1]))
    return sorted(posixpath.join(folder, PROBE_NAME + ext) for folder, ext in pairs)


# ---- the script's runs ---------------------------------------------------------------------------------------------------------------

def read_outputs(path):
    """The name=value lines the script wrote to its GITHUB_OUTPUT file, as a dict (the last write of a name wins). None when the file is
    missing or holds no line."""
    try:
        with open(path, encoding="utf-8") as f:
            lines = f.read().splitlines()
    except OSError:
        return None
    outs = {}
    for line in lines:
        if "=" in line:
            name, value = line.split("=", 1)
            outs[name] = value
    return outs or None


def run_script(folder, path, out_file):
    """Run the script of the fixture at `folder` by its file path, for one path. The environment is built here, not inherited, so no
    caller variable (REPO, GH_TOKEN, DRAFT, PR_HEAD, GREEN_HEAD, PR_ACTION, GIT_DIR) reaches the script."""
    env = {"PATH": os.environ.get("PATH", ""), "HOME": os.environ.get("HOME", ""), "EVENT": "pull_request", "BASE_SHA": "HEAD",
           "HEAD_REF": "", "SCOPE_FILES": path, "GITHUB_OUTPUT": out_file}
    done = _nowindow.run(["bash", SCRIPT], cwd=folder, env=env, stdin=subprocess.DEVNULL, capture_output=True,
                         timeout=RUN_TIMEOUT, tree=True)
    return done.returncode, read_outputs(out_file), done.stderr.decode("utf-8", "replace").strip()


def run_all(folder, paths, label):
    """-> {path: (returncode, outputs, stderr)} for each path, run in parallel (os.cpu_count workers)."""
    outdir = new_folder("out-" + label + "-" + os.urandom(4).hex())

    def one(item):
        index, path = item
        return path, run_script(folder, path, os.path.join(outdir, "%d.txt" % index))

    with concurrent.futures.ThreadPoolExecutor(max_workers=os.cpu_count() or 1) as pool:
        return dict(pool.map(one, enumerate(paths)))


# ---- trailers ------------------------------------------------------------------------------------------------------------------

NARROW = re.compile(r"^Scope-narrow:[ \t]+(\S+)[ \t]+((?:-[a-z_0-9]+)(?:,-[a-z_0-9]+)*)[ \t]+reads:[ \t]+(.+?)[ \t]*$")
DROP_SUITE = re.compile(r"^Scope-drop-suite:[ \t]+(\S+)[ \t]+reason:[ \t]+(.+?)[ \t]*$")
OUTPUT = re.compile(r"^Scope-output:[ \t]+(\S+)[ \t]+(\S+)[ \t]+->[ \t]+(\S+)[ \t]+--[ \t]+(.+?)[ \t]*$")
Trailer = collections.namedtuple("Trailer", "glob flags reads line")
# A declared change of one non-flag output, from the base value `was` to the head value `now`.
Change = collections.namedtuple("Change", "output was now reason line")
# A declared drop of a suite the selector no longer picks: `subject` is the suite path, `reason` the declaration's text.
Drop = collections.namedtuple("Drop", "kind subject reason line")


def parse_trailers(messages):
    """-> (trailers, malformed). `messages` is the text of commit messages. A `Scope-narrow:` line gives a Trailer: `reads` is a list of
    (job, step) pairs, and a read with no `/` is malformed. A `Scope-drop-suite:` line gives a Drop, and a `Scope-output:` line a Change.
    Any other `Scope-drop-` line, or a `Scope-narrow:` or `Scope-output:` line that does not parse, is malformed."""
    trailers, malformed = [], []
    for line in messages.splitlines():
        if line.startswith("Scope-output:"):
            change = OUTPUT.match(line)
            if change:
                trailers.append(Change(*change.groups(), line))
            else:
                malformed.append(line)
            continue
        if line.startswith("Scope-drop-"):
            suite = DROP_SUITE.match(line)
            if suite:
                trailers.append(Drop("suite", suite.group(1), suite.group(2), line))
            else:
                malformed.append(line)
            continue
        if not line.startswith("Scope-narrow:"):
            continue
        m = NARROW.match(line)
        reads = []
        if m:
            for part in m.group(3).split(";"):
                part = part.strip()
                if part:
                    job, sep, step = part.partition("/")
                    if not sep or not job or not step:
                        m = None
                        break
                    reads.append((job, step))
        if not m or not reads:
            malformed.append(line)
            continue
        trailers.append(Trailer(m.group(1), frozenset(f[1:] for f in m.group(2).split(",")), tuple(reads), line))
    return trailers, malformed


def covers(trailer, path, flag):
    """True when `trailer` declares the narrowing `flag` at `path`. A suite drop is named `suite:<path>` (compare_outputs), and no path
    reaches it. A Change declares no narrowing."""
    if isinstance(trailer, Change):
        return False
    if isinstance(trailer, Drop):
        return trailer.kind == "suite" and flag == "suite:" + trailer.subject
    return flag in trailer.flags and fnmatch.fnmatchcase(path, trailer.glob)


def steps_of(text):
    """{(job, step name): the step's text} of a checks.yml text, read with the step parser."""
    steps = {}
    for job in re.findall(r"^  ([\w-]+):\s*$", text, re.M):
        for st in ws.step_blocks(ws.job_block(text, job) or ""):
            name = ws.step_key(st, "name")
            if name is not None:
                steps.setdefault((job, name.strip().strip("\"'")), st)
    return steps


def head_steps(head_dir):
    """{(job, step name): the step's text} of the head's checks.yml. Empty when the file is absent."""
    try:
        with open(os.path.join(head_dir, *WORKFLOW.split("/")), encoding="utf-8") as f:
            return steps_of(f.read())
    except OSError:
        return {}


def flag_term(flag):
    return "needs.scope.outputs.%s == 'true'" % flag


def runs_on_flag(step, flag):
    return flag_term(flag) in (ws.step_key(step, "if") or "")


@functools.lru_cache(maxsize=None)
def selector_picks(path):
    """The suites the selector picks for `path` (hooks/mutate_guard.py --tests-for), run from this checkout. -> (suites, why). Cached per
    path: one call takes tens of seconds on a loaded machine, and the cases name the same paths, so each path is asked once a run."""
    done = _nowindow.run([sys.executable, os.path.join(REPO, SELECTOR), "--tests-for", path], cwd=REPO, capture_output=True,
                         timeout=300, stdin=subprocess.DEVNULL)
    if done.returncode != 0:
        return (), done.stderr.decode("utf-8", "replace").strip() or "exit %d" % done.returncode
    return tuple(line.strip() for line in done.stdout.decode("utf-8", "replace").splitlines() if line.strip().endswith(".py")), None


def guard_input_globs(head_dir):
    try:
        with open(os.path.join(head_dir, *GUARD_INPUTS.split("/")), encoding="utf-8") as f:
            lines = f.read().splitlines()
    except OSError:
        return []
    return [re.sub(r"\s", "", line.split("#", 1)[0]) for line in lines if line.split("#", 1)[0].strip()]


def proof_problems(head_dir, path, flag, trailer, steps, globs):
    """The F3 causes that stop one declared narrowing from being proven. Each message names one cause."""
    out = []
    for job, step in trailer.reads:
        st = steps.get((job, step))
        if st is None:
            out.append("F3 the trailer for %s -%s names step %s/%s, which the head checks.yml lacks" % (path, flag, job, step))
        elif not runs_on_flag(st, flag):
            out.append("F3 the trailer for %s -%s names step %s/%s, which is not gated on %r" % (path, flag, job, step, flag_term(flag)))
    picks, why = selector_picks(path)
    if why is not None:
        out.append("F3 the selector cannot name the suites of %s: %s" % (path, why))
    for suite in picks:
        for (job, step), st in steps.items():
            if suite in (ws.run_body(st) or "") and runs_on_flag(st, flag):
                out.append("F3 suite %s tests %s and runs in %s/%s, which is gated on the dropped %s" % (suite, path, job, step, flag))
    if flag == "guard" and any(fnmatch.fnmatchcase(path, g) for g in globs):
        out.append("F3 %s is a .github/guard-inputs.txt path, so it may not lose guard" % path)
    return out


def narrowing_problem(where, flag):
    """The F1 cause of a narrowing no trailer names: a flag the base sets and the head does not (Scope-narrow), or a suite the base picks
    and the head drops (`suite:<path>`, Scope-drop-suite)."""
    if flag.startswith("suite:"):
        return ("F1 undeclared suite drop: %s drops %s (the base picks it, the head does not) and no Scope-drop-suite trailer names it"
                % (where, flag[len("suite:"):]))
    return "F1 undeclared narrowing: %s drops %s (base true, head not true) and no Scope-narrow trailer names it" % (where, flag)


def declares(trailer, base, head):
    """True when `trailer` is a Change that names exactly the change from `base` to `head` of its output."""
    if not isinstance(trailer, Change):
        return False
    was, now = base.get(trailer.output), head.get(trailer.output)
    return was != now and (trailer.was, trailer.now) == (was, now)


def compare_outputs(where, base, head, trailers=()):
    """-> (problems, narrowings, widenings) for one input: `base` and `head` are the two scripts' output dicts on it, and `where` names it.
    A flag the base sets and the head does not is a narrowing; a flag only the head sets is a widening. `suites` is a list of suites, or
    `all`. Base `all` with a head list is a problem that no trailer declares. Otherwise a suite the base picks and the head drops is a
    narrowing (`suite:<path>`) that a Scope-drop-suite trailer may declare, and a suite only the head picks, or head `all` over a base
    list, is a widening. Each other non-flag output must be equal on both sides, or a Change of `trailers` must declare it (F6)."""
    problems, narrowings, widenings = [], [], []
    base_suites, head_suites = base.get("suites", ""), head.get("suites", "")
    base_all, head_all = base_suites.strip() == "all", head_suites.strip() == "all"
    base_set, head_set = set(base_suites.split()), set(head_suites.split())
    if base_all and not head_all:
        problems.append("F1 suites narrowed on %s: the base runs all suites, the head picks %r" % (where, head_suites))
    elif not base_all and not head_all:
        narrowings.extend((where, "suite:" + name) for name in sorted(base_set - head_set))
    if (head_all and not base_all) or (not base_all and not head_all and head_set - base_set):
        widenings.append((where, "suites"))
    for name in sorted((set(base) | set(head)) - {"suites"}):
        if name in NON_FLAG_OUTPUTS:
            declared = any(isinstance(t, Change) and t.output == name and declares(t, base, head) for t in trailers)
            if base.get(name) != head.get(name) and not declared:
                problems.append("F6 non-flag output %s changed on %s: base %r, head %r" % (name, where, base.get(name), head.get(name)))
            continue
        was, now = base.get(name) == "true", head.get(name) == "true"
        if was and not now:
            narrowings.append((where, name))
        elif now and not was:
            widenings.append((where, name))
    return problems, narrowings, widenings


class Verdict(collections.namedtuple("Verdict", "problems narrowings widenings runs warnings")):
    """problems: one message per cause; narrowings and widenings: (path, flag) pairs; runs: how many script runs the check made; warnings:
    one line per trailer that does not parse or matches no narrowing. differential prints each one to stderr; a warning never fails (F7)."""


def differential(base_dir, head_dir, paths, trailers=(), malformed=()):
    """Compare the two fixture folders over `paths`. Each folder is a git repository whose checkout holds the script and its inputs."""
    warnings = ["warning: malformed Scope trailer, read as nothing: %s" % line for line in malformed]
    problems = []
    base = run_all(base_dir, paths, "base")
    head = run_all(head_dir, paths, "head")
    narrowings, widenings = [], []
    for path in paths:
        rc, outs, err = base[path]
        if rc != 0 or not outs:
            raise AssertionError("F5 the base script fails on %s (exit %d, outputs %s): the oracle is unread, so the result is unknown%s"
                                 % (path, rc, "none" if not outs else "present", " — " + err[-200:] if err else ""))
    for path in paths:
        rc, houts, err = head[path]
        if rc != 0 or not houts:
            problems.append("F4 the head script exits %d on %s and writes %s" % (rc, path, "no output" if not houts else "output"))
            continue
        found, narrowed, widened = compare_outputs(path, base[path][1], houts, trailers)
        problems.extend(found)
        narrowings.extend(narrowed)
        widenings.extend(widened)
    steps = head_steps(head_dir)
    globs = guard_input_globs(head_dir)
    proven = {}
    for path, flag in narrowings:
        covering = [t for t in trailers if covers(t, path, flag)]
        if not covering:
            problems.append(narrowing_problem(path, flag))
        for trailer in covering:
            key = (path, flag, trailer.line)
            if isinstance(trailer, Trailer) and key not in proven:
                proven[key] = proof_problems(head_dir, path, flag, trailer, steps, globs)
                problems.extend(proven[key])
    for trailer in trailers:
        if isinstance(trailer, Change):
            if not any(declares(trailer, base[path][1], head[path][1]) for path in paths):
                warnings.append("warning: trailer matches no output change in this run: %s" % trailer.line)
        elif not any(covers(trailer, path, flag) for path, flag in narrowings):
            warnings.append("warning: trailer matches no narrowing in this run: %s" % trailer.line)
    for line in warnings:
        sys.stderr.write(line + "\n")
    return Verdict(problems, narrowings, widenings, 2 * len(paths) + len(proven), warnings)


# ---- the real checkout's sides ---------------------------------------------------------------------------------------------------

def real_range():
    """(base_sha, head_sha, head_from_source) of the real differential. The base is env SCOPE_DIFF_BASE (required, never skipped). The head
    is env SCOPE_DIFF_HEAD's commit when that is set (head_from_source), else this checkout's HEAD. F5 when the base names no commit, or
    when the checkout is shallow: the base commit may then be missing history."""
    base_ref = os.environ.get("SCOPE_DIFF_BASE", "").strip()
    if not base_ref:
        raise AssertionError("F5 SCOPE_DIFF_BASE is unset: the base commit is the oracle, so the differential cannot run (it never skips)")
    done = git(git_source(), "rev-parse", "--verify", "--quiet", base_ref + "^{commit}", check=False)
    if done.returncode != 0:
        raise AssertionError("F5 SCOPE_DIFF_BASE %r names no commit here: the oracle is unread, so the result is unknown" % base_ref)
    base_sha = done.stdout.decode().strip()
    shallow = git(git_source(), "rev-parse", "--is-shallow-repository", check=False).stdout.decode().strip()
    if shallow == "true":
        raise AssertionError("F5 this checkout is shallow: the base commit %s may be missing history, so the result is unknown" % base_sha)
    head_ref = os.environ.get("SCOPE_DIFF_HEAD", "").strip()
    head_sha = git(git_source(), "rev-parse", "--verify", "--quiet", (head_ref or "HEAD") + "^{commit}").stdout.decode().strip()
    return base_sha, head_sha, bool(head_ref)


def real_range_trailers(base_sha, head_sha):
    """The Scope trailers of the commits in base..head, and the malformed ones (parse_trailers)."""
    log = git(git_source(), "log", "--format=%B", "%s..%s" % (base_sha, head_sha), check=False).stdout.decode("utf-8", "replace")
    return parse_trailers(log)


def real_sides(name):
    """(base_dir, head_dir, paths, trailers, malformed, head_label). The base is the real range's base, exported from the git source. The
    head is this checkout, or the range's head commit exported from the git source."""
    base_sha, head_sha, from_source = real_range()
    base_dir = make_fixture(os.path.join(new_folder(name), "base"))
    base_paths = export_commit(base_sha, base_dir)
    head_dir = make_fixture(os.path.join(new_folder(name), "head"))
    if from_source:
        head_paths = export_commit(head_sha, head_dir)
        label = head_sha
    else:
        head_paths = checkout_paths(REPO)
        copy_files(REPO, head_paths, head_dir)
        label = "this checkout"
    trailers, malformed = real_range_trailers(base_sha, head_sha)
    paths = sorted(set(base_paths) | set(head_paths))
    return base_dir, head_dir, paths, trailers, malformed, label


def fixture_sides(name, base_files, mutate=None):
    """Two fixture folders for the machinery cases. Both hold this checkout's copy of the scope files and script, so the cases hold
    without SCOPE_DIFF_BASE: the real differential is the only case that reads the base commit. `mutate(rel, text) -> text` is applied
    to the head copy only. Only the SCOPE_INPUTS and the script are copied, so a fixture is small."""
    base_dir = make_fixture(os.path.join(new_folder(name), "base"))
    head_dir = make_fixture(os.path.join(new_folder(name), "head"))
    for rel in base_files:
        with open(os.path.join(REPO, *rel.split("/")), "rb") as f:
            data = f.read()
        for folder in (base_dir, head_dir):
            target = os.path.join(folder, *rel.split("/"))
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with open(target, "wb") as f:
                f.write(data)
    if mutate is not None:
        for rel in base_files:
            target = os.path.join(head_dir, *rel.split("/"))
            with open(target, encoding="utf-8", newline="") as f:
                text = f.read()
            changed = mutate(rel, text)
            if changed != text:
                with open(target, "w", encoding="utf-8", newline="") as f:
                    f.write(changed)
    return base_dir, head_dir


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise AssertionError("the fixture's mutation text occurs %d times, so the mutant is not unique: %r" % (text.count(old), old))
    return text.replace(old, new)


FIXTURE_FILES = (SCRIPT, QUEUE_SCOPE, WORKFLOW, SELECTOR, GREEN_HEAD, COMMENT_ONLY) + SCOPE_INPUTS


# ---- the cases -------------------------------------------------------------------------------------------------------------------

class ScopeInputs(unittest.TestCase):
    """The skip rule's list, the scanner that keeps it equal to the script's reads, and the probe paths."""

    def test_skip_list_names_each_file_the_script_reads(self):
        """Each file the script or QUEUE_SCOPE reads, by a name in its shell code or in the script's inline Python block, or loads by an
        import of that block."""
        with open(os.path.join(REPO, SCRIPT), encoding="utf-8") as f:
            text = f.read()
        self.assertTrue(INLINE_PYTHON.search(text), "F7 the script's inline Python block is not found, so block_reads reads nothing")
        with open(os.path.join(REPO, QUEUE_SCOPE), encoding="utf-8") as f:
            queue_reads = script_reads(f.read(), posixpath.dirname(QUEUE_SCOPE))
        scanned = script_reads(text) | block_reads(text) | queue_reads
        expected = set(SKIP_LIST) - {SCRIPT, THIS_FILE} - set(LOADED_BY_IMPORT)
        self.assertEqual(sorted(expected - scanned), [],
                         "F7 the skip list names a file neither script reads: remove it from SKIP_LIST")
        self.assertEqual(sorted(scanned - expected - set(NOT_TAKEN)), [],
                         "F7 one of the two scripts reads a file the skip list lacks (add it to SKIP_LIST, or to NOT_TAKEN with its reason)")
        self.assertEqual(sorted(set(LOADED_BY_IMPORT) - set(SKIP_LIST)), [],
                         "F7 the inline block loads a file the skip list lacks (add it to SKIP_LIST)")
        for rel, loader in LOADED_BY_IMPORT.items():
            with open(os.path.join(REPO, loader), encoding="utf-8") as f:
                strings = {node.value for node in ast.walk(ast.parse(f.read()))
                           if isinstance(node, ast.Constant) and isinstance(node.value, str)}
            self.assertTrue(set(rel.split("/")) <= strings,
                            "F7 %s no longer names %s, so its LOADED_BY_IMPORT entry is stale" % (loader, rel))

    def test_scanner_keeps_a_hash_inside_quotes_as_text(self):
        self.assertEqual(script_reads("sed 's/#.*//' hooks/guard-set.txt\n"), {"hooks/guard-set.txt"},
                         "a `#` inside single quotes is text, so the read after it is still seen")
        self.assertEqual(script_reads('echo "a#b.txt"\n'), set(), "a `#` inside double quotes is text, and `a#b.txt` is no path")
        self.assertEqual(script_reads("v=${y##*/}; cat landed-dirs.txt\n"), {"landed-dirs.txt"},
                         "a `##` inside a parameter expansion is no comment")
        self.assertEqual(script_reads('echo "x # y"; cat landed-dirs.txt\n'), {"landed-dirs.txt"},
                         "a `#` after a space inside double quotes is text: the read after it is seen")

    def test_scanner_skips_a_lone_quote_in_a_comment(self):
        text = "# don't read hooks/mutate_guard.py here\ncat lint/layout.json  # it's the layout\n"
        self.assertEqual(script_reads(text), {"lint/layout.json"},
                         "an apostrophe in a comment is no open quote, and a path named in a comment is no read")

    def test_scanner_reads_a_script_named_in_a_substitution_in_quotes(self):
        text = '[ -n "$(HEAD_SHA="${PR_HEAD:-}" bash "$(dirname "$0")/green-head.sh")" ] && cat landed-dirs.txt\n'
        self.assertEqual(script_reads(text), {".github/scripts/green-head.sh", "landed-dirs.txt"},
                         "a `$(` inside double quotes is code: the script it runs is read, and so is the read after the test")

    def test_scanner_reads_a_root_prefixed_file_from_the_repo_root(self):
        # Named failure: the script's deriver and checks.yml are named as "$root/<path>", so a scanner that reads only `$(dirname ...)/` and
        # bare words loses both, and a change to either would not run the differential. Control: a `$root/` directory is no file read.
        self.assertEqual(script_reads('deriver="$root/lint/workflow_steps.py"\n'), {"lint/workflow_steps.py"},
                         "a `$root/` word names a file from the repo root, quoted or not")
        self.assertEqual(script_reads('python3 -I "$deriver" "$root/.github/workflows/checks.yml" "$root/hooks"\n'),
                         {".github/workflows/checks.yml"},
                         "a `$root/` yml file is read, and a `$root/` directory with no file extension is no read")

    def test_scanner_reads_a_path_named_in_a_substitution_in_quotes(self):
        self.assertEqual(script_reads('x="$(cat lint/layout.json)"\n'), {"lint/layout.json"},
                         "the path a substitution reads is read even when the substitution sits in double quotes")

    def test_scanner_keeps_a_hash_in_a_quote_that_spans_lines_as_text(self):
        text = "python3 -c '# step one\nprint(1)'; cat lint/layout.json\n"
        self.assertEqual(script_reads(text), {"lint/layout.json"},
                         "a `#` inside a quote is text, so the quote closes on its own line and the read after it is seen")

    def test_scanner_keeps_an_apostrophe_inside_double_quotes_as_text(self):
        self.assertEqual(script_reads('echo "it\'s the layout"; cat lint/layout.json\n'), {"lint/layout.json"},
                         "an apostrophe inside double quotes is text, not the start of a quote")

    def test_scanner_reads_through_nested_quotes(self):
        self.assertEqual(script_reads('echo "$(cat lint/layout.json "a \'b\' c")"; cat landed-dirs.txt\n'),
                         {"lint/layout.json", "landed-dirs.txt"},
                         "the quotes inside a substitution in double quotes close in turn: the read inside and the read after are seen")

    def test_scanner_fails_on_a_quote_it_cannot_close(self):
        with self.assertRaises(AssertionError) as caught:
            script_reads("echo don't; cat landed-dirs.txt\n")
        self.assertTrue(str(caught.exception).startswith("the scanner cannot tokenize the script"), str(caught.exception))

    def test_scanner_reads_a_path_in_backticks(self):
        self.assertEqual(script_reads("x=`cat lint/layout.json`; cat landed-dirs.txt\n"), {"lint/layout.json", "landed-dirs.txt"},
                         "a backtick substitution is code: the read inside it is seen, and so is the read after it")
        self.assertEqual(script_reads('echo "`cat lint/layout.json`"\n'), {"lint/layout.json"},
                         "a backtick substitution inside double quotes is code too")
        self.assertEqual(script_reads("# `cat lint/layout.json`\ncat landed-dirs.txt\n"), {"landed-dirs.txt"},
                         "a backtick in a comment is text, and the path it names is no read")

    def test_identical_scope_inputs_skip(self):
        base = make_fixture(new_folder("skip-same-base"))
        head = make_fixture(new_folder("skip-same-head"))
        for folder in (base, head):
            for rel in SKIP_LIST:
                target = os.path.join(folder, *rel.split("/"))
                os.makedirs(os.path.dirname(target), exist_ok=True)
                with open(target, "w", encoding="utf-8") as f:
                    f.write("same\n")
        self.assertEqual(inputs_differ(base, head), [], "identical scope inputs leave the differential to skip")

    def test_a_changed_guard_set_runs(self):
        base = make_fixture(new_folder("skip-guard-base"))
        head = make_fixture(new_folder("skip-guard-head"))
        for folder, text in ((base, "agent_brief.py\n"), (head, "agent_brief.py\nlease.py\n")):
            os.makedirs(os.path.join(folder, "hooks"), exist_ok=True)
            with open(os.path.join(folder, "hooks", "guard-set.txt"), "w", encoding="utf-8") as f:
                f.write(text)
        self.assertEqual(inputs_differ(base, head), ["hooks/guard-set.txt"],
                         "a change to hooks/guard-set.txt runs the differential (the skip rule's other side)")

    def test_probes_take_one_path_per_directory_and_extension(self):
        probes = probe_paths(["lint/a.py", "lint/b.py", "lint/c.sh", "README.md", "bin/x", "docs/map/y.md"])
        self.assertEqual(probes, sorted(["bin/zz-scope-probe", "docs/map/zz-scope-probe.md", "lint/zz-scope-probe.py",
                                         "lint/zz-scope-probe.sh", "zz-scope-probe.md"]),
                         "one probe per directory and extension pair: lint/.py once, not once per file")


def script_reads(text, folder=".github/scripts"):
    """The repo paths a shell script names as words it may read or run, from its code. Comments are skipped, quoted text is text (a
    quote may span lines), and a `$(...)` is code even inside double quotes: its words are read as code of their own. A word that a
    top-level `)` closes (a case pattern) is left out; a `$(dirname ...)/` prefix makes the word relative to `folder` (the script's own), a `$root/`
    prefix (the script's repo root) makes it relative to the repo root, and a bare word is relative to the repo root too (the script's
    working directory)."""
    words = []
    _code(text, 0, False, words)
    found = set()
    for word, closed_by_paren in words:
        if closed_by_paren and "$(" not in word:
            continue
        dirname = re.search(r"\$\(dirname[^)]*\)/", word)
        prefix = dirname or re.search(r"\$root/", word)
        rest = word[prefix.end():] if prefix else word
        if not re.fullmatch(r"[A-Za-z0-9_./-]+\.(?:txt|json|py|sh|yml)", rest):
            continue
        found.add(posixpath.normpath(posixpath.join(folder if dirname else ".", rest)))
    return found


# Each inline program: its single-quoted argument, which ends at the quote before the next argument (`"$...`) or a redirect (`2>`).
# A later quote would take the shell words after the program into it.
INLINE_PYTHON = re.compile(r"python3 -I -c '(.*?)'(?=[ \t]+(?:\"\$|2>))", re.S)


def block_reads(text):
    """The hooks files the script's inline Python program reads: a name it gives as a string (the selector it runs), or an import. The
    shell scanner reads the program as quoted text, so ast reads its code here. A name that is no file of hooks/ is no read."""
    found = set()
    for program in INLINE_PYTHON.findall(text):
        for node in ast.walk(ast.parse(program)):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module]
            elif isinstance(node, ast.Constant) and isinstance(node.value, str):
                names = [node.value]
            else:
                continue
            for name in names:
                rel = "hooks/" + (name if name.endswith(".py") else name + ".py")
                if re.fullmatch(r"hooks/[A-Za-z_][A-Za-z0-9_]*\.py", rel) and os.path.isfile(os.path.join(REPO, rel)):
                    found.add(rel)
    return found


def _unclosed(where):
    return AssertionError("the scanner cannot tokenize the script: a quote or `$(` is not closed (at character %d)" % where)


def _code(text, i, nested, words):
    """Read shell code from text[i] into `words`, as (word text, closed_by_paren) pairs. With `nested` (inside a `$(`), stop after the `)`
    that closes it and return the index after it; otherwise read to the end of text and return len(text)."""
    word, n = [], len(text)

    def flush(closed_by_paren=False):
        if word:
            words.append(("".join(word), closed_by_paren))
            del word[:]

    while i < n:
        c = text[i]
        if c == "\\" and i + 1 < n:
            word.append(text[i:i + 2])
            i += 2
        elif c == "'":
            end = text.find("'", i + 1)
            if end < 0:
                raise _unclosed(i)
            word.append(text[i + 1:end])
            i = end + 1
        elif c == '"':
            i = _double(text, i + 1, word, words)
        elif text.startswith("$(", i):
            start = i
            i = _code(text, i + 2, True, words)
            word.append(text[start:i])  # the substitution's own text stays in its word; its words are read above
        elif c == "`":
            end = text.find("`", i + 1)
            if end < 0:
                raise _unclosed(i)
            _code(text[i + 1:end], 0, False, words)  # a backtick substitution is code too: its words are read as a script
            word.append(text[i:end + 1])
            i = end + 1
        elif c == ")" and nested:
            flush()
            return i + 1
        elif c == ")":
            flush(closed_by_paren=True)
            i += 1
        elif c == "#" and not word and (i == 0 or text[i - 1] in " \t\n;&()"):
            end = text.find("\n", i)
            i = n if end < 0 else end
        elif c in " \t\n;&(":
            flush()
            i += 1
        else:
            word.append(c)
            i += 1
    if nested:
        raise _unclosed(i)
    flush()
    return i


def _double(text, i, word, words):
    """Read a double-quoted string from text[i] (after its opening quote) into `word`, quote marks left out. A `$(` inside it is code.
    -> the index after the closing quote."""
    n = len(text)
    while i < n:
        c = text[i]
        if c == "\\" and i + 1 < n:
            word.append(text[i:i + 2])
            i += 2
        elif c == '"':
            return i + 1
        elif text.startswith("$(", i):
            start = i
            i = _code(text, i + 2, True, words)
            word.append(text[start:i])
        elif c == "`":
            end = text.find("`", i + 1)
            if end < 0:
                raise _unclosed(i)
            _code(text[i + 1:end], 0, False, words)
            word.append(text[i:end + 1])
            i = end + 1
        else:
            word.append(c)
            i += 1
    raise _unclosed(i)


class FixtureFailureClasses(unittest.TestCase):
    """The differential's failure classes, each on a fixture the case makes from the base commit. Each case names its cause."""

    def test_an_arm_that_drops_a_flag_is_an_undeclared_narrowing(self):
        base, head = fixture_sides(
            "f1", FIXTURE_FILES,
            mutate=lambda rel, text: replace_once(text, 'bin/ci-job) on="$on code " ;;', 'bin/ci-job) on="$on " ;;')
            if rel == SCRIPT else text)
        verdict = differential(base, head, ["bin/ci-job"])
        self.assertIn(("bin/ci-job", "code"), verdict.narrowings)
        self.assertIn(("bin/ci-job", "install_pr"), verdict.narrowings)
        self.assertEqual([p for p in verdict.problems if p.startswith("F1 ")],
                         ["F1 undeclared narrowing: bin/ci-job drops code (base true, head not true) and no Scope-narrow trailer names it",
                          "F1 undeclared narrowing: bin/ci-job drops install_pr (base true, head not true) and no Scope-narrow trailer names it"],
                         "one undeclared narrowing per dropped flag: install_pr is set from code, so dropping code drops both")

    def test_identical_scripts_are_the_green_control(self):
        base, head = fixture_sides("green", FIXTURE_FILES)
        verdict = differential(base, head, ["bin/ci-job", "lint/zz-scope-probe.py", "hooks/guard.py"])
        self.assertEqual(verdict.problems, [], "identical scripts show no narrowing and no non-flag change")
        self.assertEqual(verdict.narrowings, [])

    def test_a_reverted_narrowing_trailer_prints_a_line_and_does_not_fail(self):
        # A declared narrowing the head no longer makes (reverted, or never made): its trailer stays in the history, so it prints.
        base, head = fixture_sides("f2", FIXTURE_FILES)
        trailers, malformed = parse_trailers("Scope-narrow: docs/* -code reads: checks-3/Scope differential suite\n"
                                             "Scope-output: pr_full true -> false -- never made\n"
                                             "Scope-output: pr_full true false\n")
        with contextlib.redirect_stderr(io.StringIO()) as printed:
            verdict = differential(base, head, ["bin/ci-job"], trailers, malformed)
        self.assertEqual(verdict.problems, [], "a trailer that matches no narrowing is a printed line, not a failure")
        self.assertEqual([line.split(": Scope-")[0] for line in verdict.warnings],
                         ["warning: malformed Scope trailer, read as nothing", "warning: trailer matches no narrowing in this run",
                          "warning: trailer matches no output change in this run"], verdict.warnings)
        for line in verdict.warnings:
            self.assertIn(line + "\n", printed.getvalue(), "the warning is written to stderr: %r" % printed.getvalue())

    def test_a_mistyped_trailer_prints_a_line_and_the_correct_one_still_covers(self):
        # The mistyped line does not parse, so it is read as nothing and prints. The correct line after it covers both narrowings, so no
        # F1 remains; its F3 proof fails only on the step it names, which the head does not have (checks.yml).
        base, head = fixture_sides(
            "f7-mistyped", FIXTURE_FILES,
            mutate=lambda rel, text: replace_once(text, 'bin/ci-job) on="$on code " ;;', 'bin/ci-job) on="$on " ;;')
            if rel == SCRIPT else text)
        trailers, malformed = parse_trailers("Scope-narrow: bin/ci-job code reads: checks-3/x\n"
                                             "Scope-narrow: bin/ci-job -code,-install_pr reads: checks-3/No such step\n")
        with contextlib.redirect_stderr(io.StringIO()) as printed:
            verdict = differential(base, head, ["bin/ci-job"], trailers, malformed)
        self.assertEqual([p for p in verdict.problems if not p.startswith("F3 ")], [], verdict.problems)
        self.assertEqual(len(malformed), 1, "a trailer without a `-flag` is malformed, and it is read as nothing")
        self.assertEqual(len(verdict.warnings), 1, "only the mistyped line prints: the correct one matches a narrowing")
        self.assertTrue(verdict.warnings[0].startswith("warning: malformed Scope trailer, read as nothing: Scope-narrow: bin/ci-job code"),
                        verdict.warnings[0])
        self.assertIn(verdict.warnings[0] + "\n", printed.getvalue(), "the mistyped line is written to stderr: %r" % printed.getvalue())

    def test_a_declared_narrowing_whose_step_is_missing_is_f3(self):
        base, head = fixture_sides(
            "f3-missing", FIXTURE_FILES,
            mutate=lambda rel, text: replace_once(text, 'bin/ci-job) on="$on code " ;;', 'bin/ci-job) on="$on " ;;')
            if rel == SCRIPT else text)
        trailers, _ = parse_trailers("Scope-narrow: bin/ci-job -code,-install_pr reads: checks-3/No such step\n")
        verdict = differential(base, head, ["bin/ci-job"], trailers)
        self.assertEqual([p for p in verdict.problems if p.startswith("F1 ")], [], "the trailer covers the narrowing")
        self.assertEqual([p for p in verdict.problems if p.startswith("F3 the trailer")],
                         ["F3 the trailer for bin/ci-job -code names step checks-3/No such step, which the head checks.yml lacks",
                          "F3 the trailer for bin/ci-job -install_pr names step checks-3/No such step, which the head checks.yml lacks"])

    def test_a_declared_narrowing_whose_step_is_not_gated_is_f3(self):
        base, head = fixture_sides(
            "f3-gate", FIXTURE_FILES,
            mutate=lambda rel, text: replace_once(text, 'bin/ci-job) on="$on code " ;;', 'bin/ci-job) on="$on " ;;')
            if rel == SCRIPT else (replace_once(text, "jobs:\n", "jobs:\n  ungated:\n    runs-on: ubuntu-latest\n    steps:\n"
                                                "      - name: Lint step\n        run: python3 lint/test_scope_differential.py\n")
                                   if rel == WORKFLOW else text))
        trailers, _ = parse_trailers("Scope-narrow: bin/ci-job -code,-install_pr reads: ungated/Lint step\n")
        verdict = differential(base, head, ["bin/ci-job"], trailers)
        self.assertEqual([p for p in verdict.problems if p.startswith("F1 ")], [], "the trailer covers the narrowing")
        self.assertEqual([p for p in verdict.problems if p.startswith("F3 the trailer")],
                         ["F3 the trailer for bin/ci-job -code names step ungated/Lint step, which is not gated on "
                          "\"needs.scope.outputs.code == 'true'\"",
                          "F3 the trailer for bin/ci-job -install_pr names step ungated/Lint step, which is not gated on "
                          "\"needs.scope.outputs.install_pr == 'true'\""])

    def test_a_guard_input_path_may_not_lose_guard(self):
        base, head = fixture_sides(
            "f3-guard", FIXTURE_FILES,
            mutate=lambda rel, text: replace_once(text, 'hooks/guard.py|hooks/guard_*.py|hooks/guard-set.txt) on="$on $W $R $Z $X $S code guard sweep " ;;',
                                                  'hooks/guard.py|hooks/guard_*.py|hooks/guard-set.txt) on="$on $W $R $Z $X $S code sweep " ;;')
            if rel == SCRIPT else text)
        trailers, _ = parse_trailers("Scope-narrow: hooks/guard.py -guard reads: checks-3/Lint step\n")
        verdict = differential(base, head, ["hooks/guard.py"], trailers)
        self.assertIn("F3 hooks/guard.py is a .github/guard-inputs.txt path, so it may not lose guard", verdict.problems)

    def test_a_head_that_exits_non_zero_is_f4(self):
        base, head = fixture_sides("f4", FIXTURE_FILES, mutate=lambda rel, text: text + "\nexit 3\n" if rel == SCRIPT else text)
        verdict = differential(base, head, ["bin/ci-job"])
        self.assertEqual([p.split(" on ")[0] for p in verdict.problems], ["F4 the head script exits 3"])

    def test_an_unreadable_base_fails_and_never_skips(self):
        saved = os.environ.pop("SCOPE_DIFF_BASE", None)
        try:
            with self.assertRaises(AssertionError) as caught:
                real_sides("f5-unset")
        finally:
            if saved is not None:
                os.environ["SCOPE_DIFF_BASE"] = saved
        self.assertTrue(str(caught.exception).startswith("F5 SCOPE_DIFF_BASE is unset"), str(caught.exception))

    def test_a_base_that_fails_is_f5(self):
        base, head = fixture_sides("f5-base", FIXTURE_FILES)
        with open(os.path.join(base, SCRIPT), "a", encoding="utf-8") as f:
            f.write("\nexit 3\n")
        with self.assertRaises(AssertionError) as caught:
            differential(base, head, ["bin/ci-job"])
        self.assertTrue(str(caught.exception).startswith("F5 the base script fails on bin/ci-job"), str(caught.exception))

    def test_a_changed_non_flag_output_is_f6(self):
        base, head = fixture_sides("f6", FIXTURE_FILES,
                                   mutate=lambda rel, text: replace_once(text, "queue=false pr_full=true ", "queue=false pr_full=false ")
                                   if rel == QUEUE_SCOPE else text)
        # No trailer, a trailer for another output, and one with the values swapped: none declares this change.
        others, _ = parse_trailers("Scope-output: mutation_report true -> false -- another output\n"
                                   "Scope-output: pr_full false -> true -- the other direction\n")
        for trailers in ((), others):
            with self.subTest(trailers=trailers), contextlib.redirect_stderr(io.StringIO()):
                verdict = differential(base, head, ["bin/ci-job"], trailers)
                self.assertEqual(verdict.problems, ["F6 non-flag output pr_full changed on bin/ci-job: base 'true', head 'false'"])

    def test_a_named_non_flag_change_passes(self):
        base, head = fixture_sides("f6-named", FIXTURE_FILES,
                                   mutate=lambda rel, text: replace_once(text, "queue=false pr_full=true ", "queue=false pr_full=false ")
                                   if rel == QUEUE_SCOPE else text)
        trailers, malformed = parse_trailers("Scope-output: pr_full true -> false -- a meant change\n")
        verdict = differential(base, head, ["bin/ci-job"], trailers, malformed)
        self.assertEqual((verdict.problems, verdict.warnings), ([], []), "the trailer names this output and both its values")

    def test_a_widening_is_counted_and_does_not_fail(self):
        base, head = fixture_sides(
            "widen", FIXTURE_FILES,
            mutate=lambda rel, text: replace_once(text, 'bin/ci-job) on="$on code " ;;', 'bin/ci-job) on="$on code guard " ;;')
            if rel == SCRIPT else text)
        verdict = differential(base, head, ["bin/ci-job"])
        self.assertEqual(verdict.problems, [], "a widening does not fail")
        self.assertIn(("bin/ci-job", "guard"), verdict.widenings)

    def test_a_suite_drop_does_not_clear_a_flag_narrowing(self):
        # F17: a Scope-drop-suite trailer covers only the `suite:<path>` narrowing it names. Under the mutant that lets it cover any path and
        # flag (covers returns `trailer.kind == "suite"`), the dropped `code` and `install_pr` are declared and no F1 cause prints.
        base, head = fixture_sides(
            "f17-suite-drop", FIXTURE_FILES,
            mutate=lambda rel, text: replace_once(text, 'bin/ci-job) on="$on code " ;;', 'bin/ci-job) on="$on " ;;')
            if rel == SCRIPT else text)
        trailers, _ = parse_trailers("Scope-drop-suite: lint/test_ci_scope.py reason: retired with its check\n"
                                     "Scope-output: pr_full true -> false -- an output change declares no narrowing\n")
        with contextlib.redirect_stderr(io.StringIO()):
            verdict = differential(base, head, ["bin/ci-job"], trailers)
        self.assertIn(("bin/ci-job", "code"), verdict.narrowings, "the head drops code, so there is a flag narrowing to refuse")
        self.assertEqual([p for p in verdict.problems if p.startswith("F1 ")],
                         ["F1 undeclared narrowing: bin/ci-job drops code (base true, head not true) and no Scope-narrow trailer names it",
                          "F1 undeclared narrowing: bin/ci-job drops install_pr (base true, head not true) and no Scope-narrow trailer names it"],
                         "a Scope-drop-suite trailer names a suite, never a flag: both dropped flags stay undeclared")


class ProbePaths(unittest.TestCase):
    """A folder rule that stops covering a new file shows up on the probe path of that folder."""

    def test_a_listed_lint_folder_shows_on_its_probe_as_a_widening(self):
        base, head = fixture_sides(
            "probe", FIXTURE_FILES,
            mutate=lambda rel, text: replace_once(text, "testing/*|lint/*|.github/dependabot.yml) on=\"$on code \" ;;",
                                                  "testing/*|lint/test_ci_scope.py|.github/dependabot.yml) on=\"$on code \" ;;")
            if rel == SCRIPT else text)
        probe = "lint/zz-scope-probe.py"
        verdict = differential(base, head, [probe, "lint/test_ci_scope.py"])
        self.assertIn((probe, "guard"), verdict.widenings,
                      "the probe of lint/ takes the catch-all's flags once lint/* stops listing it: a widening, printed")
        self.assertEqual(verdict.problems, [], "a widening does not fail; the probe shows it")


class SampleDifferential(unittest.TestCase):
    """The differential over SAMPLE_PATHS of this checkout against the base commit (the real product, no fixture mutant)."""

    def test_sample_paths_show_no_undeclared_narrowing(self):
        base, head, _, trailers, malformed, label = real_sides("sample")
        paths = list(SAMPLE_PATHS) + probe_paths(SAMPLE_PATHS)
        if not inputs_differ(base, head):
            self.skipTest("the scope inputs match on both sides: the differential is skipped (the base is the head)")
        verdict = differential(base, head, paths, trailers, malformed)
        self.assertEqual(verdict.problems, [], "\n".join(verdict.problems))


class EveryPath(unittest.TestCase):
    """The differential over every path of the base and head trees, and the probe paths of their directory and extension pairs."""

    def test_no_path_of_the_tree_narrows_without_a_trailer(self):
        base, head, paths, trailers, malformed, label = real_sides("every")
        if not inputs_differ(base, head):
            self.skipTest("the scope inputs match on both sides: the differential is skipped (the base is the head)")
        all_paths = sorted(set(paths) | set(probe_paths(paths)))
        verdict = differential(base, head, all_paths, trailers, malformed)
        sys.stderr.write("scope differential: %d paths, %d runs, head %s, %d widenings printed\n"
                         % (len(all_paths), verdict.runs, label, len(verdict.widenings)))
        for path, flag in verdict.widenings:
            sys.stderr.write("  widening: %s %s\n" % (path, flag))
        self.assertEqual(verdict.problems, [], "\n".join(verdict.problems[:20]) + ("" if len(verdict.problems) <= 20 else
                                                                                    "\n... and %d more" % (len(verdict.problems) - 20)))


class RealHistory(unittest.TestCase):
    """The hook for a real history: base SCOPE_DIFF_BASE against head SCOPE_DIFF_HEAD, both commits. It skips when SCOPE_DIFF_HEAD is unset."""

    def test_base_against_the_history_head(self):
        if not os.environ.get("SCOPE_DIFF_HEAD", "").strip():
            self.skipTest("SCOPE_DIFF_HEAD is unset: no real history is named for this run")
        base, head, paths, trailers, malformed, label = real_sides("history")
        verdict = differential(base, head, sorted(set(paths) | set(probe_paths(paths))), trailers, malformed)
        self.assertEqual(verdict.problems, [], "\n".join(verdict.problems[:20]))




# ---- diff mode: both scripts on a commit range ------------------------------------------------------------------------------------------

LEG_TIMEOUT = 300  # seconds for one scope.run; a merge queue run's selector can take tens of seconds on a loaded machine
PROBE_DOC = "docs/design/" + PROBE_NAME + ".md"  # a new file under a landed dir (landed-dirs.txt): the landed rule's added name


def side_inputs(folder):
    """The scope inputs one side's tree holds, in the form scope.run takes them: landed-dirs.txt's lines, guard-inputs.txt's text (None when
    the side has none) and hooks/guard-set.txt's lines (False when the side has no such file). The side's script reads them from the scratch
    repo that scope.run makes, so each side's run gets the inputs of its own tree."""
    def text(rel):
        raw = read_side(folder, rel)
        return None if raw is None else raw.decode("utf-8")
    landed = text("landed-dirs.txt") or ""
    guard_set = text("hooks/guard-set.txt")
    return {"landed": landed.splitlines(), "guard_inputs": text(GUARD_INPUTS),
            "guard_set": False if guard_set is None else guard_set.splitlines()}


@functools.lru_cache(maxsize=None)
def leg_sides():
    """(base_dir, head_dir, trailers, malformed) of real_sides, once per run. Never skipped: the leg's green control (base and head alike)
    must be a real run. The trailers are the Scope trailers of the real range, the ones the differential reads too."""
    base_dir, head_dir, _, trailers, malformed, _ = real_sides("diff-leg")
    return base_dir, head_dir, trailers, malformed


def leg_outputs(scenario):
    """-> (base outputs, head outputs): both scripts run by scope.run on the scenario's commits. Each side's script runs from its own tree (its
    selector and its scope inputs); the commits, the environment and the gh stub are the same for both."""
    base_dir, head_dir = leg_sides()[:2]
    return tuple(scope.run(script=os.path.join(folder, *SCRIPT.split("/")), timeout=LEG_TIMEOUT, **side_inputs(folder), **scenario)
                 for folder in (base_dir, head_dir))


class DiffModeLeg(unittest.TestCase):
    """Both scripts on a commit range, with the event and env each branch reads. SCOPE_FILES mode never reaches these branches: `suites` stays
    `all` there, the guard-inputs pass and the records-only skip do not run, and HEAD...HEAD never fires the landed-dirs rule. A difference
    fails with the flag or output it changed (compare_outputs). Each case names its scenario; the base outputs are asserted first, so a
    case that stops reaching its branch fails as it is, not as a pass."""

    def assert_no_difference(self, base, head, where, paths, trailers=None):
        """The leg's verdict on one scenario. Each narrowing needs a trailer that covers it at one of `paths`: the range's trailers, or
        `trailers` in their place. A Scope-output trailer of the same list clears the output change it names. A covering Scope-narrow trailer is then proven on the head tree (proof_problems). The head tree is this
        checkout (leg_sides), so a head-side read sees the change under test."""
        if trailers is None:
            trailers = leg_sides()[2]
        problems, narrowings, _ = compare_outputs(where, base, head, trailers)
        head_dir = leg_sides()[1]
        steps, globs = head_steps(head_dir), guard_input_globs(head_dir)
        for _, flag in narrowings:
            covering = [t for t in trailers if any(covers(t, path, flag) for path in paths)]
            if not covering:
                problems.append(narrowing_problem(where, flag))
            for trailer in covering:
                if isinstance(trailer, Trailer):
                    for path in paths:
                        if covers(trailer, path, flag):
                            problems.extend(proof_problems(head_dir, path, flag, trailer, steps, globs))
        self.assertEqual(problems, [], "\n".join(problems))

    def test_a_merge_queue_run_keeps_the_suites_it_picks(self):
        # F1: the selector's list is what the run runs; a head that picks no suite runs fewer than the base. F11: a whole-tree suite the head
        # drops is an undeclared narrowing too (the list is the same test a suite drop is).
        base, head = leg_outputs(dict(event="merge_group", paths=["lint/test_ci_scope.py"], existing=["lint/test_ci_scope.py"],
                                      selector_limit=300))
        self.assertNotEqual(base["suites"].strip(), "all", "the base picks suites on a merge queue run: %r" % base["suites"])
        self.assertIn("lint/test_ci_scope.py", base["suites"].split(), "the base's pick names the test file it changed")
        self.assert_no_difference(base, head, "merge_group lint/test_ci_scope.py", ["lint/test_ci_scope.py"])

    def test_a_records_only_delta_after_a_green_head_skips_its_suites(self):
        # F3: the records-only skip is computed only off SCOPE_FILES, after a green head; a head that loses it runs more, and one that
        # gains it skips a delta it should not.
        base, head = leg_outputs(dict(paths=["lib/delta.py"], green=["bin/ci-job", "lib/delta.py"], contents={"lib/delta.py": "X = 1  # new\n"},
                                      green_contents={"lib/delta.py": "X = 1  # old\n"}))
        self.assertEqual(base["records_only_skip"], "true", "the base skips a comment-only delta after a green head")
        self.assert_no_difference(base, head, "comment-only delta after a green head", ["lib/delta.py"])

    def test_a_records_only_skip_refuses_a_code_path_in_the_delta(self):
        # F3: a delta with a path that is not records or comment-only keeps every flag on.
        base, head = leg_outputs(dict(paths=["docs/records.md", "bin/ci-job"], contents={"bin/ci-job": "changed again\n"},
                                      green=["bin/ci-job"], green_contents={"bin/ci-job": "changed\n"}))
        self.assertEqual(base["records_only_skip"], "false", "the base keeps the run for a code path in the delta")
        self.assert_no_difference(base, head, "delta with bin/ci-job after a green head", ["docs/records.md", "bin/ci-job"])

    def test_a_draft_on_a_base_with_no_queue_is_unqueued(self):
        # F3: a draft on an unqueued base is the one run before nothing, so draft_unqueued is true.
        base, head = leg_outputs(dict(paths=["README.md"], draft=True, rules=scope.PLAIN_RULES))
        self.assertEqual(base["draft_unqueued"], "true", "the base marks a draft on an unqueued base unqueued")
        self.assert_no_difference(base, head, "draft on a base with no queue", ["README.md"])

    def test_a_draft_on_a_queued_base_is_not_unqueued(self):
        # F3: on a queued base the draft run is the one before the queue, so draft_unqueued stays false.
        base, head = leg_outputs(dict(paths=["README.md"], draft=True, rules=scope.QUEUE_RULES))
        self.assertEqual(base["draft_unqueued"], "false", "the base leaves a draft on a queued base for the queue")
        self.assert_no_difference(base, head, "draft on a queued base", ["README.md"])

    def test_a_ready_run_on_a_queued_base_with_an_earlier_green_run_is_proven(self):
        # F3: queued_ready and draft_proven are set only on a ready run of a queued base; draft_proven needs the earlier run of this head.
        base, head = leg_outputs(dict(paths=["README.md"], pr_action="ready_for_review", rules=scope.QUEUE_RULES,
                                      runs=[green_reader.checks_run(8, "HEAD")],
                                      jobs={"8": {"scope": "success", "all-jobs-passed": "success"}}))
        self.assertEqual((base["queued_ready"], base["draft_proven"]), ("true", "true"), "the base proves the draft: %r" % base)
        self.assert_no_difference(base, head, "ready run, queued base, green earlier run", ["README.md"])

    def test_a_ready_run_on_a_queued_base_without_an_earlier_green_run_is_not_proven(self):
        # F3: with no readable earlier run, draft_proven is false and the lint jobs run.
        base, head = leg_outputs(dict(paths=["README.md"], pr_action="ready_for_review", rules=scope.QUEUE_RULES))
        self.assertEqual((base["queued_ready"], base["draft_proven"]), ("true", "false"), "no earlier run: %r" % base)
        self.assert_no_difference(base, head, "ready run, queued base, no earlier run", ["README.md"])

    def test_a_guard_input_path_keeps_the_windows_guard(self):
        # F2: an agents/*.md path is a guard input, so the guard-inputs pass turns windows_guard on.
        base, head = leg_outputs(dict(paths=["agents/builder.md"], existing=["agents/builder.md"]))
        self.assertEqual(base["windows_guard"], "true", "the base's guard-inputs pass turns windows_guard on for agents/builder.md")
        self.assert_no_difference(base, head, "agents/builder.md", ["agents/builder.md"])

    def test_a_new_file_under_a_landed_dir_turns_on_its_arms(self):
        # F2: the landed-dirs rule (diff mode, the non-SCOPE_FILES read) turns code, guard and windows_guard on for a new landed file.
        base, head = leg_outputs(dict(paths=[PROBE_DOC]))
        self.assertEqual([base[name] for name in ("code", "guard", "windows_guard")], ["true"] * 3,
                         "the base turns the arms on for a new file under docs/design")
        self.assert_no_difference(base, head, PROBE_DOC + " (diff mode)", [PROBE_DOC])

    def test_a_scope_files_run_turns_on_the_arms_of_a_new_landed_file(self):
        # F2: the same rule in SCOPE_FILES mode, read over the real range (the branch that runs with a SCOPE_FILES list).
        base, head = leg_outputs(dict(paths=[PROBE_DOC], scope_files=[PROBE_DOC]))
        self.assertEqual([base[name] for name in ("code", "guard", "windows_guard")], ["true"] * 3,
                         "the base turns the arms on for a new landed file named in SCOPE_FILES")
        self.assert_no_difference(base, head, PROBE_DOC + " (SCOPE_FILES)", [PROBE_DOC])

    # ---- queue runs, records-only skips, suite drops and integration runs ------------------------------------------------------------

    def test_a_non_python_change_on_a_merge_queue_run_runs_every_suite(self):
        # F1: a change no selector maps (bin/ci-job is no .py file) runs every suite on a queue run; a head that picks a list runs fewer.
        base, head = leg_outputs(dict(event="merge_group", paths=["bin/ci-job"], selector_limit=300))
        self.assertEqual(base["suites"].strip(), "all", "the base runs every suite for a change no selector maps: %r" % base["suites"])
        self.assert_no_difference(base, head, "merge_group bin/ci-job", ["bin/ci-job"])

    def test_a_selector_change_on_a_merge_queue_run_runs_every_suite(self):
        # F1: the selector's own file is a selector change, so a queue run runs every suite; a head that picks a list runs fewer.
        base, head = leg_outputs(dict(event="merge_group", paths=[SELECTOR], selector_limit=300))
        self.assertEqual(base["suites"].strip(), "all", "the base runs every suite for a selector change: %r" % base["suites"])
        self.assert_no_difference(base, head, "merge_group " + SELECTOR, [SELECTOR])

    def test_a_merge_queue_run_picks_the_suite_that_imports_a_changed_module(self):
        # F1: a queue run on hooks/limits.py picks hooks/test_limits.py, which imports it; a head that picks no importer suite runs fewer.
        base, head = leg_outputs(dict(event="merge_group", paths=["hooks/limits.py"], existing=["hooks/limits.py", "hooks/test_limits.py"],
                                      base_texts={"hooks/test_limits.py": "import limits\n"}, selector_limit=300))
        self.assertIn(" hooks/test_limits.py ", base["suites"], "the base picks the suite that imports the changed module: %r" % base["suites"])
        self.assert_no_difference(base, head, "merge_group hooks/limits.py", ["hooks/limits.py"])

    def test_a_whole_tree_suite_the_head_drops_passes_with_its_drop_trailer(self):
        # F11: a suite the base picks and the head drops is an undeclared narrowing, and the drop trailer declares it. Under the mutant that
        # removes lint/test_check_python_floor.py from WHOLE_TREE_SUITES, the case above is red and this one is green with the trailer.
        suite = "lint/test_check_python_floor.py"
        base, head = leg_outputs(dict(event="merge_group", paths=["lint/test_ci_scope.py"], existing=["lint/test_ci_scope.py"],
                                      selector_limit=300))
        self.assertIn(" " + suite + " ", base["suites"], "the base runs the whole-tree suite %s: %r" % (suite, base["suites"]))
        drop = parse_trailers("Scope-drop-suite: %s reason: retired with its check\n" % suite)[0][0]
        self.assert_no_difference(base, head, "merge_group lint/test_ci_scope.py", ["lint/test_ci_scope.py"], trailers=[*leg_sides()[2], drop])

    def test_a_flag_narrowing_is_proven_by_its_scope_narrow_trailer_in_the_leg(self):
        # F11: the leg reads Scope-narrow trailers too, and proves each one on the head tree. A trailer that names a step the head lacks is
        # an F3 cause, and no F1 cause is printed for the narrowing it covers.
        base = {"suites": "all", "code": "true"}
        head = {"suites": "all", "code": "false"}
        trailer = parse_trailers("Scope-narrow: docs/* -code reads: no-such-job/no-such-step\n")[0][0]
        with self.assertRaises(AssertionError) as caught:
            self.assert_no_difference(base, head, "docs/x.md", ["docs/x.md"], trailers=[trailer])
        message = str(caught.exception)
        self.assertIn("F3 the trailer for docs/x.md -code names step no-such-job/no-such-step, which the head checks.yml lacks", message)
        self.assertNotIn("F1", message, "a covered narrowing prints no F1 cause: %s" % message)

    def test_a_named_output_change_passes_in_the_leg(self):
        base = {"suites": "all", "mutation_report": "false"}
        head = {"suites": "all", "mutation_report": "true"}
        trailers = parse_trailers("Scope-output: mutation_report false -> true -- a meant change\n")[0]
        self.assert_no_difference(base, head, "docs/x.md", ["docs/x.md"], trailers=trailers)

    def test_a_code_python_change_after_a_green_head_keeps_its_suites(self):
        # F3: a change to a .py file that is not comment-only is not a records-only delta, so the run keeps its suites. Under the mutant that
        # never reads the comment-only check, every .py change skips its suites.
        base, head = leg_outputs(dict(paths=["lib/tidy.py"], contents={"lib/tidy.py": "def tidy(x):\n    return x + 2\n"},
                                      green=["lib/tidy.py"], green_contents={"lib/tidy.py": "def tidy(x):\n    return x + 1\n"}))
        self.assertEqual(base["records_only_skip"], "false", "the base keeps the suites of a code change to a .py file: %r" % base)
        self.assert_no_difference(base, head, "code .py change after a green head", ["lib/tidy.py"])

    def test_a_comment_only_python_change_after_a_green_head_skips_its_suites(self):
        # Green control beside the case above: the same file changes in a comment only, which the records-only skip allows.
        green, changed = scope.COMMENT_EDIT
        base, head = leg_outputs(dict(paths=["lib/tidy.py"], contents={"lib/tidy.py": changed},
                                      green=["lib/tidy.py"], green_contents={"lib/tidy.py": green}))
        self.assertEqual(base["records_only_skip"], "true", "the base skips the suites of a comment-only change: %r" % base)
        self.assert_no_difference(base, head, "comment-only .py change after a green head", ["lib/tidy.py"])

    def test_an_integration_branch_pull_request_runs_the_mutation_report(self):
        # F12: a pull request from an integration branch (the batch-* head the script reads) sets mutation_report; the leg compares it, so a
        # head that drops it is a problem.
        base, head = leg_outputs(dict(paths=["README.md"], head_ref="batch-7"))
        self.assertEqual(base["mutation_report"], "true", "the base runs the mutation report for an integration branch: %r" % base)
        self.assert_no_difference(base, head, "README.md from batch-7", ["README.md"])


if __name__ == "__main__":
    unittest.main()
