#!/usr/bin/env python3
"""Plumbing shared by hooks/mutate_guard.py and janitor/mutate_sweep.py.

Both files run the same shape of mutation test: apply one literal string replacement to a
source file, run a fixture suite against the mutated copy, and classify the result as KILLED,
SURVIVED, or WRONG CAUSE (a red suite whose FAIL lines never name the case the mutation's label
says it breaks). Before this module, `safe_name`, `job_count`, `skip_reason`, and the
SURVIVED / WRONG CAUSE verdict-and-tally printing were each written out twice, and the two
copies had already started to drift: janitor/mutate_sweep.py's own `safe_name` lacked the
digest suffix hooks/mutate_guard.py's carries (see `safe_name` below), so the exact filename
collision that suffix was written to fix could still happen on the janitor side. Importing this
module instead of a second copy is what closes that gap for good, not just for today.

STDLIB ONLY, AND NOTHING RUNS AT IMPORT TIME beyond defining these names. Both callers are
checks: an import error or a syntax error here takes both mutation tests down at once instead of one,
so this file stays small, has no side effects on import, and takes on no new dependency.

What stays OUT of this module, and why: `mutation_parts` and `run_mutant` are NOT shared, even
though both files name a function by that name. Each file's own `MUTATIONS` list packs its
entry tuples in a different field order (hooks/mutate_guard.py: label, old, new, target?,
required?, only_on?, target defaulting to "guard"; janitor/mutate_sweep.py: label, target, old,
new, required, only_on?, target always required) and `run_mutant` mutates one bare file in one
case and lays out a whole multi-file scaffold directory in the other. Forcing those into one
shared shape means either reordering hundreds of literal mutation tuples that are themselves the
tested check content (the reordering itself becoming a real chance to misfile a field and quietly
weaken a mutation), or writing a shared function that takes the field order as a parameter,
which recreates the duplication as a configuration option instead of removing it. Neither closes
real duplication; both add the fragility this module exists to avoid. They stay two local
functions, each shaped by its own file's `MUTATIONS`.
"""
import ast
import glob
import hashlib
import itertools
import json
import os
import pathlib
import queue
import random
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import Future, ThreadPoolExecutor

from select_words import select_argv

# A saved verdict is filed under this version too: bump it when a change alters what a verdict means.
MUTATE_TOOL_VERSION = "1"
# The folder each judged mutant's verdict is saved in. Read at call time: unset means no save and no reuse.
VERDICT_DIR_ENV = "MUTATE_VERDICT_DIR"
# Saved verdicts last written longer ago than this are pruned when a run starts.
VERDICT_KEEP_SECONDS = 7 * 24 * 3600

# The folder guard_tree copies from. Read at call time, so a test can point it elsewhere.
HOOKS_DIR = os.path.dirname(os.path.abspath(__file__))

# How many red lines a wrong cause prints before it stops. A wrong cause usually carries one or
# two, and the bound keeps a mutation that breaks half the suite from burying the rest of the run.
WRONG_CAUSE_LINES_SHOWN = 10


class StaleMutant(Exception):
    """A mutant's anchor text is in no guard module."""


class AmbiguousMutant(Exception):
    """A mutant's anchor text is in the guard modules more than once."""


def guard_files(folder: str):
    """Every guard module in `folder`: guard.py and its guard_*.py siblings, sorted."""
    return sorted(glob.glob(os.path.join(folder, "guard*.py")))


def anchor_files(folder: str):
    """Every file a guard mutant may be anchored in: the guard modules, then git_reads.py, which
    holds the reads of the repository and of sessions that the guard and the janitor share, then
    proc_env.py, the one home of the exec-environment session-tag read, then reread_check.py,
    the one home of the handoff-unread and compaction-audit checks the guard calls, then own_session.py, the one home of
    the own get_session read that guard_merge.py and lint/report_guard.py both import, then shared_names.py, the one home
    of the brief marker rows the guard reads, then start_session_audit.py, the PostToolUse start checks the guard suite runs."""
    shared = [os.path.join(folder, name) for name in ("git_reads.py", "proc_env.py", "reread_check.py", "own_session.py",
                                                      "shared_names.py", "start_session_audit.py")]
    return guard_files(folder) + [path for path in shared if os.path.exists(path)]


def module_files(folder: str):
    """Every module in `folder` that a copied guard may import: each *.py but the suites (test_*) and
    the harnesses (mutate_*, prove_*), sorted. A copy of this set cannot miss a new shared module.
    It lists the folder, not git: a mutation scaffold is not a git tree, and testing/tracked_tree.py
    does not land beside the hooks."""
    return sorted(os.path.join(folder, name) for name in os.listdir(folder)
                  if name.endswith(".py") and not name.startswith(("test_", "mutate_", "prove_")))


def data_files(folder: str):
    """Every JSON file directly in `folder`: the data a hook reads beside itself, such as limits.json (read by
    limits.py), route_rows.json and ci_wait_cap.json. A copy takes this listing with its modules, so a new data file
    cannot be missing from the copy and fail a read only in the mutation shards."""
    return sorted(os.path.join(folder, name) for name in os.listdir(folder) if name.endswith(".json"))


class MutantFileError(Exception):
    """A file in the mutant folder that cannot supply rows. Its message names the file, so a run that would drop rows ends."""


def literal_assign(text, name, rel, once=False):
    """The value of the first module-level `name = <literal>` assignment in `text`, which is parsed and never run. Raise
    ValueError when there is none, the text does not parse, or the value is not a literal. `once` also refuses a text
    that writes `name` anywhere else (a second assignment, `+=`, `.append`), since no parse would see that change."""
    try:
        tree = ast.parse(text, filename=rel)
    except SyntaxError as error:
        raise ValueError("%s does not parse: %s" % (rel, error)) from error
    if once and sum(isinstance(node, ast.Name) and node.id == name for node in ast.walk(tree)) > 1:
        raise ValueError("%s names %s more than once: assign it one time, as one literal" % (rel, name))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(target, ast.Name) and target.id == name for target in node.targets):
            try:
                return ast.literal_eval(node.value)
            except (ValueError, TypeError, SyntaxError) as error:
                raise ValueError("%s: %s is not a literal (%s)" % (rel, name, error)) from error
    raise ValueError("%s has no %s assignment" % (rel, name))


def folder_files(folder: str):
    """(path, rows) for each *.py file directly in `folder`, in sorted slug order (the name without .py). A missing folder
    holds none, and a subfolder is not a rule file. No file is run: its ROWS is read by literal_assign with `once`, so the
    loader takes only what the MUTATE_SINCE base reader takes. A file that cannot be read that way, whose ROWS is not a
    list, or that holds a row that is not a 5- or 6-field tuple raises MutantFileError naming the file."""
    if not os.path.isdir(folder):
        return []
    names = [name for name in os.listdir(folder)
             if name.endswith(".py") and os.path.isfile(os.path.join(folder, name))]
    found = []
    for name in sorted(names, key=lambda name: name[:-len(".py")]):
        path = os.path.join(folder, name)
        try:
            with open(path, encoding="utf-8") as handle:
                rows = literal_assign(handle.read(), "ROWS", path, once=True)
        except (OSError, ValueError) as error:  # the message names the file
            raise MutantFileError("%s does not load: %s" % (path, error)) from error
        if not isinstance(rows, (list, tuple)):
            raise MutantFileError("%s has no ROWS list" % path)
        for row in rows:
            if not isinstance(row, tuple) or len(row) not in (5, 6):
                raise MutantFileError("%s has a row that is not a 5- or 6-field tuple: %r" % (path, row))
        found.append((path, list(rows)))
    return found


def assemble_mutations(table, folder: str):
    """The table, then each folder row in folder_files order. A label is used once: a folder row that repeats a label of
    the table, or of an earlier file, raises MutantFileError naming the file and where the label already is."""
    where = {}
    for row in table:
        where.setdefault(row[0], "the table")
    assembled = list(table)
    for path, rows in folder_files(folder):
        for row in rows:
            if row[0] in where:
                raise MutantFileError("%s repeats the label %r, already in %s" % (path, row[0], where[row[0]]))
            where[row[0]] = path
            assembled.append(row)
    return assembled


def guard_tree(dest: str) -> None:
    """Copy every module in HOOKS_DIR (module_files) and every data file beside them (data_files) into `dest`, so a
    copied guard.py finds its siblings beside it, never the real ones, and a module they import or a file they read
    cannot be left out. bin/verdict goes to <parent of dest>/bin/verdict, where _nowindow.py looks for it, so `dest`
    sits one folder below a folder the caller owns. A verdict already there stays: copies that share a parent run at
    the same time, and a rewrite could be read half done."""
    os.makedirs(dest, exist_ok=True)
    for path in module_files(HOOKS_DIR) + data_files(HOOKS_DIR):
        shutil.copy(path, dest)
    # swlshiv_precompaction reads its section names from this file; a copy without it makes no stand reads.
    prompt = os.path.join(HOOKS_DIR, "precompact_handoff_prompt.md")
    if os.path.isfile(prompt):
        shutil.copy(prompt, dest)
    # A copy with no bin/verdict has no hang check, so every hang limit read from it is 0.
    verdict = os.path.join(HOOKS_DIR, os.pardir, "bin", "verdict")
    beside = os.path.join(os.path.dirname(os.path.abspath(dest)), "bin")
    if os.path.isfile(verdict) and not os.path.isfile(os.path.join(beside, "verdict")):
        os.makedirs(beside, exist_ok=True)
        shutil.copy(verdict, beside)


def find_anchor(folder: str, old: str, files=None):
    """Return (path, text) of the one guard module or git_reads.py in `folder` that holds `old`
    exactly once. Raise StaleMutant on zero matches, AmbiguousMutant on two or more, across all.
    `files` (folder-relative names) replaces that list: a known defect names the file it plants in."""
    hits = []
    paths = anchor_files(folder) if files is None else [os.path.join(folder, name) for name in files]
    for path in paths:
        # Universal newlines: a checkout may hold CRLF, and an anchor spells a line break "\n".
        try:
            with open(path, encoding="utf-8") as handle:
                text = handle.read()
        except FileNotFoundError:
            if files is None:
                raise
            raise StaleMutant("STALE: %s is not in %s" % (os.path.relpath(path, folder), folder))
        hits.extend([(path, text)] * text.count(old))
    if not hits:
        raise StaleMutant("STALE: anchor text is in no guard module in %s" % folder)
    if len(hits) > 1:
        raise AmbiguousMutant("anchor text matches %d times in %s" % (
            len(hits), ", ".join(sorted({os.path.basename(p) for p, _ in hits}))))
    return hits[0]


def apply_mutant(tree: str, old: str, new: str, files=None) -> str:
    """Replace `old` with `new` in the one guard module in `tree` that holds it (or in `files`, see
    find_anchor). Return its path. Write nothing when the anchor is stale or ambiguous."""
    path, text = find_anchor(tree, old, files)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text.replace(old, new, 1))
    return path


# The longest base of a name on each platform. On Windows a guard mutant's root is `<run folder>\<stem>_<name>\<tracked
# path>`, and Windows refuses a path past 259 characters without LongPathsEnabled. With the 60-character base that root
# runs to 275 characters here (a 100-character run folder, the sim_lease stem, the 94-character skills file). At 24 it
# runs to 239. Posix has no such limit, so its names keep the 60-character base.
WINDOWS_BASE = 24
POSIX_BASE = 60


def safe_name(label: str) -> str:
    """Turn a mutation label into a filesystem stem that stays unique, even case-insensitively.

    Two real labels in hooks/mutate_guard.py's own MUTATIONS differ only in the case
    of one letter. One reads "-D", the other reads "-d", inside the branch-delete flags. An
    alnum-to-underscore mapping alone keeps letter case, so both produced the identical name on
    a case-insensitive filesystem (Windows): one file, one config directory, two mutant runs
    racing to write it. The digest covers the exact label text. It does not depend on letter
    case, and it does not depend on where the mutation sits in a MUTATIONS list. Two different
    labels collide here only if their digests also collide.

    The base is cut to WINDOWS_BASE characters on Windows, not POSIX_BASE, because the name is a folder in a
    guard mutant's path, and Windows refuses a path past 259 characters (see WINDOWS_BASE). The digest is the
    same on every platform, so the names stay unique at either length.
    """
    base_len = WINDOWS_BASE if os.name == "nt" else POSIX_BASE
    base = "".join(ch if ch.isalnum() else "_" for ch in label)[:base_len]
    digest = hashlib.sha1(label.encode("utf-8")).hexdigest()[:8]
    return "%s_%s" % (base, digest)


def job_count() -> int:
    """How many suites to run at once: MUTATE_JOBS, else the CPU count, at least one."""
    try:
        wanted = int(os.environ.get("MUTATE_JOBS", "") or 0)
    except ValueError:
        wanted = 0
    return max(1, wanted or os.cpu_count() or 1)


def skip_reason(only_on):
    """Return why a mutation marked `only_on` does not run on this platform, or None to run it.

    `only_on` is "posix", "windows" or "linux", for a mutation whose broken code path only exists on
    one platform (e.g. a POSIX-only `ps` arm never reached on Windows, or a /proc read that macOS
    lacks too). A mutation that carries no
    `only_on` at all runs on every platform, and this returns None for it too.
    """
    if only_on is None:
        return None
    if only_on == "linux":
        if sys.platform.startswith("linux"):
            return None
        return "linux-only, this platform is %s" % sys.platform
    here = "windows" if sys.platform.startswith("win") else "posix"
    if only_on == here:
        return None
    return "%s-only, this platform is %s" % (only_on, here)


_ERROR_HEADER = re.compile(r"^ERROR: ")
_RULE_LINE = re.compile(r"^(=|-){10,}\s*$")


def diagnostic_lines(output: str) -> list:
    """Each unittest `ERROR: ...` header in `output`, then that block's final exception line.

    A case that throws prints no FAIL line, so a WRONG CAUSE report built from FAIL lines alone
    shows only `FAILED (errors=1)` and loses the exception (a TimeoutExpired on Windows run
    42063704930). A block runs from its header to the next rule line of `=` or `-`; the dashed
    rule right under the header is skipped. Blocks with no traceback give the header alone."""
    lines = output.splitlines()
    found = []
    index = 0
    while index < len(lines):
        if not _ERROR_HEADER.match(lines[index]):
            index += 1
            continue
        found.append(lines[index].rstrip())
        index += 1
        if index < len(lines) and _RULE_LINE.match(lines[index]):
            index += 1
        last = None
        while index < len(lines) and not _RULE_LINE.match(lines[index]):
            if lines[index].strip():
                last = lines[index].rstrip()
            index += 1
        if last is not None:
            found.append(last)
    return found


def print_saw(lines) -> None:
    """Print the first WRONG_CAUSE_LINES_SHOWN of `lines` as `saw:` lines, then the list's total line. An empty list
    prints nothing: it has no line to show and no count to give."""
    from cut_list import render
    shown = [l.strip() for l in lines]
    if not shown:
        return
    for line in render(shown, WRONG_CAUSE_LINES_SHOWN):
        print("            saw: %s" % line, flush=True)


def control_verdict(code, red, seen=(), ran=None):
    """Judge one clean-layout control run. Return None when the suite is green on the unmutated layout,
    else (reason, lines): why every mutant of that target reads UNKNOWN, and the first lines the control saw.

    A mutant's FAIL lines prove a kill only when the same layout, unmutated, passes the suite. A layout that
    crashes (a missing sibling module, a wrong path) makes every case red whatever was mutated, and that
    reads as a kill. The exit code decides first: a crash leaves no FAIL line. A control that exits 0 but
    ran no case (`ran` is an empty list) is the other crash signature: the suite never reached its cases, so
    it proved nothing about the layout. `ran=None` means the caller has no case lines to read.
    Report mode's `score_target` applies the same idea to its clean source."""
    if code == TIMED_OUT:
        return "clean layout timed out", list(red) + list(seen)
    if code != 0:
        return "clean layout red (exit %s)" % code, list(red) + list(seen)
    if ran is not None and not ran:
        return "clean layout ran no case (exit 0)", list(seen)
    return None


def names_required(red, required: str) -> bool:
    """True when a FAIL line names the mutation's required case, or a distinctive fragment of its name."""
    return any(required in line for line in red)


def case_lines(lines):
    """The case lines of one suite's stdout: those that start PASS, FAIL or `ok ` (test_call_judge.py's pass). Every suite
    here prints its case lines with one of the three; a SKIP line is no case the run counts. The runner's `ran` list reads
    it from here."""
    return [line for line in lines if line.startswith(("PASS", "FAIL", "ok "))]


def clean_verdict(code, red, required: str) -> bool:
    """True when a result is a verdict a rerun may reuse: a clean SURVIVED (the suite exited 0), or a clean KILLED (a FAIL
    line names `required`). A signal, a nonzero exit with no FAIL line, and a wrong cause are neither, so a rerun judges
    the mutant again. It agrees with the clean reads of `report_verdict`."""
    return code == 0 or names_required(red, required)


# The code a suite run returns when it reached its time cap. A timeout is its mutant's own verdict (decision
# `mutation-report-scores-suites`): never a kill, never a survivor, counted apart from a crash.
TIMED_OUT = "timeout"


def timeout_reason(seen) -> str:
    """The reason a timed-out suite left in `seen` (its `TIMEOUT: <reason>` line), or a plain one when it left none."""
    for line in seen:
        if line.startswith("TIMEOUT:"):
            return line.partition(":")[2].strip()
    return "suite timed out"


def timed_out_run(elapsed: float):
    """run_suite's return for a suite that reached its time cap, after `elapsed` seconds: TIMED_OUT, no FAIL line,
    no case line, and the TIMEOUT line that `timeout_reason` reads back. The one home of that shape: the guard and the
    janitor both return it."""
    return TIMED_OUT, [], [], ["TIMEOUT: suite timed out after %.1fs" % elapsed]


def report_verdict(label: str, code, red, required: str, seen=()) -> str:
    """Classify and print one mutant's verdict. Returns "survived", "wrong_cause", or "killed".

    A nonzero exit plus any red line is not proof, because every red line may belong to some OTHER
    case than the one the mutation's label names. `required` is the case
    name (or a distinctive fragment of it) that must appear among the suite's own FAIL lines
    before a kill counts as proof; a red suite that misses it is WRONG CAUSE, not KILLED.
    A WRONG CAUSE also prints the red lines it actually saw, then `seen` (the suite's ERROR
    lines, see `diagnostic_lines`), as one report bounded by WRONG_CAUSE_LINES_SHOWN, because a
    bare count says nothing about which case broke. `seen` never changes the verdict: only `red` does.
    """
    if code == 0 or not red:
        print("SURVIVED    %-62s %2d red" % (label, len(red)), flush=True)
        return "survived"
    if not names_required(red, required):
        print("WRONG CAUSE %-62s %2d red, missing %r" % (
            label, len(red), required), flush=True)
        print_saw(list(red) + list(seen))
        return "wrong_cause"
    print("KILLED      %-62s %2d red" % (label, len(red)), flush=True)
    return "killed"


def staged_suite(run, required: str):
    """Run one mutant's suite in two stages. Return (code, red).

    `run(only) -> (code, red, ran)`: `only` is the required case fragment to run alone, or None
    for the full suite. `ran` is the suite's per-case result lines, passed and failed.

    Stage 1 runs only the cases named by `required`. When any `ran` line names the case, stage 1's
    (code, red) is the verdict: once the required case ran, a non-kill fails the run either way, and
    stage 1 takes about 3 s against about 450 s for the full suite. A required case that passes
    reads SURVIVED (0 red), where the full suite would read WRONG CAUSE with its saw: lines; run
    with MUTATE_FULL=1 to get those lines for diagnosis. A suite that ignores the filter runs every
    case in stage 1. A stage 1 that ran no named case falls back to the full suite: none selected,
    a crash before the case, or a required case whose only row is a SKIP, which is not collected.
    MUTATE_FULL=1 runs the full suite alone.

    A stage 1 that reaches the time cap returns TIMED_OUT at once: the cap is the verdict, and a second run
    would wait out the cap again.
    """
    if os.environ.get("MUTATE_FULL"):
        code, red, _ran = run(None)
        return code, red
    code, red, ran = run(required)
    if code == TIMED_OUT:
        return code, red
    if any(required in line for line in ran):
        return code, red
    code, red, _ran = run(None)
    return code, red


def staged_suite_seen(run, required: str):
    """`staged_suite` plus the diagnostics of the run that gave the verdict. Return (code, red, seen).

    `run(only)` returns (code, red, ran) or (code, red, ran, seen); a runner that has no `seen`
    reads as an empty one. `seen` is the last run's, which is the run `staged_suite` returned."""
    last = []

    def stage(only):
        code, red, ran, *extra = run(only)
        last[:] = extra[0] if extra else []
        return code, red, ran

    code, red = staged_suite(stage, required)
    return code, red, list(last)


def parse_shard(value):
    """Return (i, n) for a MUTATE_SHARD value "i/n" with 1 <= i <= n, else None."""
    m = re.fullmatch(r"(\d+)/(\d+)", value.strip())
    if not m or not 1 <= int(m.group(1)) <= int(m.group(2)):
        return None
    return int(m.group(1)), int(m.group(2))


def judge_control(result):
    """Why a control's mutants read UNKNOWN, as (reason, lines), or None when the clean layout is green."""
    if isinstance(result, Exception):
        return ("clean layout raised %s: %s" % (type(result).__name__, result), [])
    code, red, ran, seen = result
    return control_verdict(code, red, seen, ran)


def verdict_path(folder, verdict_key, entry):
    """The file a judged mutant is saved in: sha256 of the tool version, the run's key and the entry. A change to any
    of the three names another file, so the saved verdict misses."""
    text = json.dumps([MUTATE_TOOL_VERSION, verdict_key, entry], sort_keys=True, default=repr)
    return os.path.join(folder, hashlib.sha256(text.encode("utf-8")).hexdigest())


def digest_tree(digest, label: str, path: str) -> None:
    """Feed every file under `path`, or the one file `path` names, into `digest`. Each file is keyed by `label` and its
    path relative to `path`, with `/` separators, so the same files at another absolute path digest the same. A
    `__pycache__` folder and a `.pyc` file are skipped: a run writes bytecode, and it is not source. A missing path is
    fed as absent, so a folder that moves changes the key. Cost: each file is read once per call."""
    found = []
    if os.path.isfile(path):
        found.append((label, path))
    elif os.path.isdir(path):
        for dirpath, dirnames, names in os.walk(path):
            dirnames[:] = [name for name in dirnames if name != "__pycache__"]
            for name in names:
                if not name.endswith(".pyc"):
                    full = os.path.join(dirpath, name)
                    rel = os.path.relpath(full, path).replace(os.sep, "/")
                    found.append(("%s/%s" % (label, rel), full))
    else:
        digest.update(repr([label, None]).encode("utf-8"))
    for key, full in sorted(found):
        with open(full, "rb") as handle:
            data = handle.read()
        digest.update(repr([key, len(data)]).encode("utf-8"))
        digest.update(data)


def load_verdict(path):
    """The result saved at `path`, or None. A missing, unreadable or malformed file is a miss, never a crash. A skip is
    never saved, so a saved result has no skip."""
    try:
        with open(path, encoding="utf-8") as handle:
            saved = json.load(handle)
    except (OSError, ValueError):
        return None
    if not isinstance(saved, list) or len(saved) < 5 or not isinstance(saved[0], str) or saved[4] is not None:
        return None
    return tuple(saved)


def save_verdict(path, result):
    """Write `result` at `path` in one step: a temp file in the same folder, then os.replace, so a reader never sees a
    half-written file. A save that fails leaves no file, and the mutant is judged again on the next run."""
    folder = os.path.dirname(path)
    tmp = None
    try:
        os.makedirs(folder, exist_ok=True)
        handle, tmp = tempfile.mkstemp(dir=folder, prefix=".verdict-", suffix=".tmp")
        with os.fdopen(handle, "w", encoding="utf-8") as out:
            json.dump(list(result), out)
        os.replace(tmp, path)
    except (OSError, TypeError, ValueError):
        if tmp is not None:
            try:
                os.remove(tmp)
            except OSError:
                pass


def prune_verdicts(folder):
    """Remove the saved verdicts in `folder` last written more than VERDICT_KEEP_SECONDS ago. A folder that does not
    exist has none to prune."""
    cutoff = time.time() - VERDICT_KEEP_SECONDS
    try:
        names = os.listdir(folder)
    except OSError:
        return
    for name in names:
        path = os.path.join(folder, name)
        try:
            if os.path.isfile(path) and os.path.getmtime(path) < cutoff:
                os.remove(path)
        except OSError:
            pass


def run_mutants(entries, run_one, controls=None, control_of=None, verdict_key=None):
    """Run every entry through `run_one`, in parallel, printing each mutant's verdict as it
    lands, then the tally line. Returns 0 when every mutant was killed (a caller's own `main`
    should return that, or 1 otherwise), so a caller can end with
    `return mutate_shared.run_mutants(MUTATIONS, run_one)`.

    `run_one(entry) -> (label, code, red, required, skip[, seen[, unknown]])` is supplied by the caller: it applies
    one mutation and runs its suite however that caller lays a mutant out on disk (one file next
    to a shared work directory, or a whole per-mutant scaffold -- see this module's own
    docstring for why that part is not shared). This function owns only the parallel dispatch,
    the printed verdict, and the tally, which both callers ran through two copies of the same
    ThreadPoolExecutor loop before this extraction.

    MUTATE_SHARD=i/n (1 <= i <= n) runs only `entries[i-1::n]`, so n parallel jobs that each set one i run every
    mutant once. The slice is cut before any skip, so a skipped mutant stays in its own shard. A malformed value
    returns 1 before any mutant runs, and so does an empty slice: a shard that ran nothing proved nothing.

    `unknown`, the optional seventh field, is a reason this mutant's verdict cannot be trusted (see
    `control_verdict`). It prints `UNKNOWN <label> <reason>` with `seen` under it, counts in the tally, and
    exits 1 (decision `ci-unknown-is-red`). It is not `skip`: a skip means the mutant does not apply here and exits 0.
    A mutant whose code is TIMED_OUT prints `TIMEOUT`, counts apart from killed, survived and wrong cause, and exits 1.
    The run goes on to the next mutant.

    `controls` is {key: function returning run_suite's (code, red, ran, seen)}: one clean-layout control per
    key, and `control_of(entry)` names the key whose control judges that entry. The controls go into the same
    pool as the mutants, ahead of them, so they count in the job cap. A mutant's worker waits on its own control's
    verdict only when it saves (see `verdict_key`), and the pool has already started that control, so the wait ends.
    Results are read in submission order, so every control's result is in hand before the first mutant's is read. A red
    control, one that exits 0 with no case run, or one that raises, makes every mutant of its key read UNKNOWN. An entry whose key has no control
    raises KeyError: it never reads KILLED unchecked. A skipped entry has no control to ask for.

    `verdict_key`, with MUTATE_VERDICT_DIR set, files each judged mutant's result under sha256 of (MUTATE_TOOL_VERSION,
    verdict_key, entry). Each saves as it lands, and a run reuses a result saved under the same name. A result is saved
    only when its control is green, and never a skip or an UNKNOWN. A corrupt file is a miss. Saved files older than
    VERDICT_KEEP_SECONDS are pruned when the run starts.
    """
    shard = os.environ.get("MUTATE_SHARD")
    if shard is not None:
        picked = parse_shard(shard)
        if picked is None:
            print("ERROR MUTATE_SHARD=%r is not i/n with 1 <= i <= n" % shard)
            return 1
        whole = len(entries)
        entries = entries[picked[0] - 1::picked[1]]
        print("MUTATE_SHARD=%s: %d of %d mutations run in this shard" % (shard, len(entries), whole))
        if not entries:
            print("Nothing ran: shard %s holds no mutation" % shard)
            return 1
    jobs = job_count()
    controls = controls or {}
    if shard is not None and control_of is not None:
        used = {control_of(entry) for entry in entries}  # a shard runs only the controls its own mutants read
        controls = {key: fn for key, fn in controls.items() if key in used}
    keys = list(controls)
    print("%d mutations, %d at a time" % (len(entries), jobs))
    survivors = 0
    wrong_cause = 0
    skipped = 0
    unknown = 0
    timed_out = 0
    folder = (os.environ.get(VERDICT_DIR_ENV) or None) if verdict_key is not None else None
    if folder is not None:
        prune_verdicts(folder)
    judged = {key: Future() for key in keys}  # each control's verdict, set by its own job

    def control_job(key):
        # The default answers "not green", so a judge that raises saves no mutant of this key.
        judged_as = ("clean layout did not finish", [])
        result = None
        try:
            try:
                result = controls[key]()
            except Exception as error:  # a control that crashes reads red for its key, never ends the run
                result = error
            judged_as = judge_control(result)
        finally:
            judged[key].set_result(judged_as)
        return result

    def run_saved(entry):
        if folder is None:
            return run_one(entry)
        path = verdict_path(folder, verdict_key, entry)
        saved = load_verdict(path)
        if saved is not None:
            return saved
        result = run_one(entry)
        _label, code, red, required, skip, *more = result
        unknown_reason = more[1] if len(more) > 1 else None
        # Only a green control saves, and only a clean verdict of it (clean_verdict). The pool started this control
        # before this mutant, so the wait ends.
        if (control_of is not None and not skip and not unknown_reason and clean_verdict(code, red, required)
                and judged[control_of(entry)].result() is None):
            save_verdict(path, result)
        return result

    def work(job):
        kind, item = job
        if kind == "mutant":
            return run_saved(item)
        return control_job(item)

    verdicts = {}
    jobs_in_order = [("control", key) for key in keys] + [("mutant", entry) for entry in entries]
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        results = pool.map(work, jobs_in_order)
        for key in keys:
            next(results)  # the control's own job sets its verdict in `judged`
            verdicts[key] = judged[key].result()
        for entry, (label, code, red, required, skip, *more) in zip(entries, results):
            if skip:
                skipped += 1
                print("SKIPPED     %-62s %s" % (label, skip), flush=True)
                continue
            reason, lines = (more[1], list(more[0])) if len(more) > 1 and more[1] else (None, [])
            if control_of is not None and not reason:
                reason, lines = verdicts[control_of(entry)] or (None, [])
            if reason:
                unknown += 1
                print("UNKNOWN     %-62s %s" % (label, reason), flush=True)
                print_saw(lines)
                continue
            seen = more[0] if more else ()
            if code == TIMED_OUT:
                timed_out += 1
                print("TIMEOUT     %-62s %s" % (label, timeout_reason(seen)), flush=True)
                continue
            status = report_verdict(label, code, red, required, seen)
            if status == "survived":
                survivors += 1
            elif status == "wrong_cause":
                wrong_cause += 1
    print()
    ran = len(entries) - skipped
    killed = ran - survivors - wrong_cause - unknown - timed_out
    print("%d of %d mutations killed (%d survived, %d wrong cause, %d skipped%s%s)" % (
        killed, ran, survivors, wrong_cause, skipped, ", %d unknown" % unknown if unknown else "",
        ", %d timeout" % timed_out if timed_out else ""))
    return 1 if (survivors or wrong_cause or unknown or timed_out) else 0


# ---------------------------------------------------------------------------------------------------
# REPORT MODE (step c95, lane c95-test-value). The question: do a file's tests pin anything that
# matters, or do some pin a static result? The hand-written MUTATIONS in hooks/mutate_guard.py prove
# the guard; they do not scale to the other verdict-deciding files, so this half makes mutants
# mechanically with `ast` and scores each file. It is read on demand (`python3 hooks/mutate_guard.py
# --report`): no timer, no long-lived process, not a required CI job. Cost per file: one scaffold copy
# per mutant, plus (suites x (mutants + 1)) test-process starts. Nothing is written outside a temp folder.
#
# TWO WAYS TO COUNT A KILL WRONG, BOTH CLOSED HERE.
# 1. A crash is not a kill. A mutant counts killed only when a suite prints a FAIL line (an assertion
#    went red). A throw or an import error leaves no FAIL line and reads "crashed". A suite that reaches
#    its time cap reads "timeout", its own verdict, never a kill or a survivor.
# 2. A suite red on the clean source is not a killer. Every suite first runs on the file as it is, and a
#    mutant is that text with one edit, so a suite that reads source text sees only the planted fault.
#    A suite that is not green on the clean source is UNUSABLE for that file. A file
#    with no usable suite, a parse error, or a missing target reads UNKNOWN, never green or killed.

FAIL_LINE = re.compile(r"^FAIL(?::|\s|$)", re.M)
XCTEST_FAIL_LINE = re.compile(r"^\S[^\n]*:\d+: error: .*\bXCT\w+ failed", re.M)  # an XCTest assertion, macOS or Linux shape
SWIFT_BUILD_ERROR = re.compile(r"^(?:\S[^\n]*:\d+:\d+: )?error:", re.M)  # a Swift compile error, or a SwiftPM plugin error
NOT_RED_KINDS = frozenset({"crash", "build", "timeout"})  # the kinds that are no kill: a suite that did not reach an assertion
SCAFFOLD_SKIP = (".git", ".claude", "node_modules", "__pycache__")
_SWAPS = {ast.Eq: ast.NotEq, ast.NotEq: ast.Eq, ast.Lt: ast.GtE, ast.GtE: ast.Lt, ast.Gt: ast.LtE,
          ast.LtE: ast.Gt, ast.In: ast.NotIn, ast.NotIn: ast.In, ast.Is: ast.IsNot, ast.IsNot: ast.Is}


def _sites(tree):
    """Every place one mechanical mutant can go, in a fixed order: (kind, node, comparison index)."""
    sites = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Compare):
            sites.extend(("compare", node, i) for i, op in enumerate(node.ops) if type(op) in _SWAPS)
        elif isinstance(node, ast.BoolOp):
            sites.append(("boolop", node, None))
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            sites.append(("not", node, None))
        elif isinstance(node, ast.Constant) and isinstance(node.value, bool):
            sites.append(("const", node, None))
        elif isinstance(node, (ast.If, ast.While)):
            sites.append(("negate", node, None))
        elif isinstance(node, ast.Return):
            if node.value is not None and not (isinstance(node.value, ast.Constant) and node.value.value is None):
                sites.append(("retval", node, None))
            sites.append(("dropret", node, None))
    return sites


def _replace(tree, old, new):
    """Swap `old` for `new` in its parent. A tree has one parent per node, so the first hit is it."""
    for parent in ast.walk(tree):
        for field, value in ast.iter_fields(parent):
            if value is old:
                setattr(parent, field, new)
                return
            if isinstance(value, list):
                for index, item in enumerate(value):
                    if item is old:
                        value[index] = new
                        return


def _apply(tree, kind, node, index):
    """Apply one mutation in place. Return a short label of what changed."""
    if kind == "compare":
        before = type(node.ops[index]).__name__
        node.ops[index] = _SWAPS[type(node.ops[index])]()
        return "compare %s -> %s" % (before, type(node.ops[index]).__name__)
    if kind == "boolop":
        was = type(node.op).__name__
        node.op = ast.Or() if isinstance(node.op, ast.And) else ast.And()
        return "bool %s -> %s" % (was, type(node.op).__name__)
    if kind == "not":
        _replace(tree, node, node.operand)
        return "not dropped"
    if kind == "const":
        node.value = not node.value
        return "%s -> %s" % (not node.value, node.value)
    if kind == "negate":
        node.test = ast.UnaryOp(op=ast.Not(), operand=node.test)
        return "%s test negated" % type(node).__name__.lower()
    if kind == "retval":
        node.value = ast.Constant(value=None)
        return "return value -> None"
    _replace(tree, node, ast.Pass())
    return "return dropped"


_OPERATOR_WORDS = {ast.Eq: "==", ast.NotEq: "!=", ast.Lt: "<", ast.GtE: ">=", ast.Gt: ">", ast.LtE: "<=",
                   ast.In: "in", ast.NotIn: "not in", ast.Is: "is", ast.IsNot: "is not"}
# The operator between two operands. A comment matches first, so a word inside one is passed over; only parentheses,
# space and comments stand beside the operator there, so no string can.
_OPERATOR = re.compile(rb"#[^\r\n]*|(?P<op>\bis(?:[\s\\]+not)?\b|\bnot[\s\\]+in\b|\bin\b|[<>=!]=|<|>|\band\b|\bor\b)")


def _edit(source: str, kind: str, node, index) -> str:
    """`source` with the one mutation of the site (kind, node, index) made in its text. Every other character stays,
    so a suite that reads source text sees only the planted fault. The result is not checked: `ast_mutants` does."""
    raw = source.encode("utf-8")  # `ast` counts a column in UTF-8 bytes
    starts = [0] + [end.end() for end in re.finditer(rb"\r\n|\r|\n", raw)]

    def begin(part):
        return starts[part.lineno - 1] + part.col_offset

    def end(part):
        return starts[part.end_lineno - 1] + part.end_col_offset

    def operator(left, right, new):
        found = next(m for m in _OPERATOR.finditer(raw, end(left), begin(right)) if m.group("op"))
        return found.start("op"), found.end("op"), new

    def wrap(part, opening="(", closing=")"):
        return [(begin(part), begin(part), opening), (end(part), end(part), closing)]

    if kind == "compare":
        operands = [node.left] + node.comparators
        edits = [operator(operands[index], operands[index + 1], _OPERATOR_WORDS[_SWAPS[type(node.ops[index])]])]
    elif kind == "boolop":
        # Parentheses keep the grouping: the other word binds tighter or looser than this one.
        word = "or" if isinstance(node.op, ast.And) else "and"
        edits = wrap(node) + [operator(left, right, word) for left, right in zip(node.values, node.values[1:])]
        for value in node.values:
            if isinstance(value, ast.BoolOp):
                edits += wrap(value)
    elif kind == "not":
        edits = [(begin(node), begin(node) + len("not"), "("), (end(node), end(node), ")")]
    elif kind == "const":
        edits = [(begin(node), end(node), str(not node.value))]
    elif kind == "negate":
        edits = wrap(node.test, "(not (", "))")
    elif kind == "retval":
        start = begin(node.value)
        # `return"a"` has no space, and `returnNone` is a name.
        edits = [(start, end(node.value), " None" if raw[start - 1:start].isalnum() else "None")]
    else:
        edits = [(begin(node), end(node), "pass")]
    for start, stop, new in sorted(edits, key=lambda edit: edit[:2], reverse=True):
        raw = raw[:start] + new.encode("utf-8") + raw[stop:]
    return raw.decode("utf-8")


def _reprint_site(source: str, position: int) -> str:
    """`source` with only the site at `position` reprinted: the `if` or `while` test, the returned value, else the node.
    A site inside an f-string reprints the whole f-string, because Python below 3.12 places nothing inside one."""
    tree = ast.parse(source)
    kind, node, index = _sites(tree)[position]
    outer = next((text for text in ast.walk(tree) if isinstance(text, ast.JoinedStr)
                  and any(inner is node for inner in ast.walk(text))), None)
    span = outer or (node.test if kind == "negate" else node.value if kind == "retval" else node)
    raw = source.encode("utf-8")
    starts = [0] + [end.end() for end in re.finditer(rb"\r\n|\r|\n", raw)]
    start = starts[span.lineno - 1] + span.col_offset
    stop = starts[span.end_lineno - 1] + span.end_col_offset
    operand = node.operand if kind == "not" else None
    _apply(tree, kind, node, index)
    if outer is None and kind == "dropret":
        new = "pass"
    else:
        part = outer or (node.test if kind == "negate" else node.value if kind == "retval" else operand or node)
        new = "(%s)" % ast.unparse(ast.fix_missing_locations(part))
    return (raw[:start] + new.encode("utf-8") + raw[stop:]).decode("utf-8")


def _parses_to(text: str, wanted: str) -> bool:
    try:
        return ast.dump(ast.parse(text)) == wanted
    except (SyntaxError, ValueError):
        return False


def _sample(found, limit, seed):
    """Up to `limit` of `found`, in order, drawn the same way for every engine, so one seed keeps the
    same mutants on a .py file and on a .ts file."""
    if limit is not None and len(found) > limit:
        keep = sorted(random.Random(seed).sample(range(len(found)), limit))
        found = [found[i] for i in keep]
    return found


def ast_mutants(source: str, limit=None, seed: int = 0, lines=None):
    """Return up to `limit` [(label, mutated source)], one mutation each, repeatable for one seed.

    `lines`, when given, keeps only the sites whose node starts on one of those 1-based lines; the
    sample is drawn from what is kept. A mutant is `source` with one edit (`_edit`); a site whose edit
    does not parse to the wanted tree is reprinted alone, and one whose reprint does not either is left
    out and named on stderr. A mutant whose tree equals the source's is
    equivalent and is left out. Raises SyntaxError when `source` does not parse: the caller reads
    that as UNKNOWN.
    """
    base = ast.dump(ast.parse(source))
    wanted = None if lines is None else set(lines)
    found = []
    for position, (_kind, probe, _index) in enumerate(_sites(ast.parse(source))):
        if wanted is not None and getattr(probe, "lineno", 0) not in wanted:
            continue  # skipped before the re-parse below: a large file with a few wanted lines costs few parses
        tree = ast.parse(source)  # a fresh tree per site, so each mutant holds exactly one change
        kind, node, index = _sites(tree)[position]
        line = getattr(node, "lineno", 0)
        try:
            text = _edit(source, kind, node, index)  # before `_apply`, which changes the node it reads
        except (StopIteration, IndexError, ValueError):  # a position that does not hold what the edit looks for
            text = None
        what = _apply(tree, kind, node, index)
        mutated = ast.dump(tree)
        if mutated == base:
            continue
        if text is None or not _parses_to(text, mutated):
            text = _reprint_site(source, position)
            if not _parses_to(text, mutated):
                print("SITE LEFT OUT L%d %s: neither its edit nor its reprint parses to the wanted tree" % (line, what),
                      file=sys.stderr, flush=True)
                continue
        found.append(("L%d %s" % (line, what), text))
    return _sample(found, limit, seed)


# The JavaScript and TypeScript engine runs in its own process, because its parser is the typescript
# package (hooks/mutate_js.mjs). Cost: one `node` start per file mutated.
JS_ENGINE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mutate_js.mjs")


TYPESCRIPT_INSTALL = ["npm", "ci", "--ignore-scripts", "--no-audit", "--no-fund"]


def _holds_typescript(folder: str) -> bool:
    return os.path.isfile(os.path.join(folder, "node_modules", "typescript", "lib", "typescript.js"))


def _typescript_dir(repo: str, sha: str, profile: dict, deps_root: str):
    """Where the engine finds typescript: (a node_modules folder or None, why there is none). (None, "") is a tool
    with its own. Else the child's install of `sha`, then one install of the tool's own lockfile under `deps_root`.
    A child install that is refused ends the search with its cause."""
    tool = os.path.dirname(os.path.dirname(JS_ENGINE))
    if _holds_typescript(tool):
        return None, ""
    if profile.get("link", "node_modules") == "node_modules":
        folder, why = _ensure_deps(repo, sha, profile, deps_root)
        if why:
            return None, why
        if folder and _holds_typescript(folder):
            return os.path.join(folder, "node_modules"), ""
    files = {}
    try:
        for name in ("package.json", "package-lock.json"):
            with open(os.path.join(tool, name), "rb") as handle:
                files[name] = handle.read()
    except OSError as error:
        return None, "the tool's own lockfile cannot be read: %s" % error
    key = hashlib.sha1(b"\0".join(files.values()))
    folder = os.path.join(deps_root, "typescript-" + key.hexdigest()[:16])
    npm = shutil.which(TYPESCRIPT_INSTALL[0])
    if not os.path.exists(os.path.join(folder, "DONE")) and not npm:
        return None, "npm is not on PATH"
    os.makedirs(folder, exist_ok=True)
    for name, data in files.items():
        with open(os.path.join(folder, name), "wb") as handle:
            handle.write(data)
    why = _install_once(folder, [[npm] + TYPESCRIPT_INSTALL[1:]])
    return (None, why) if why else (os.path.join(folder, "node_modules"), "")


def js_mutants(path: str, limit=None, seed: int = 0, lines=None, typescript=None):
    """Return up to `limit` [(label, mutated source)] for one .js/.mjs/.cjs/.jsx/.ts/.mts/.cts/.tsx
    file, sampled as `ast_mutants` samples. `lines` keeps only the sites that start on those lines.
    Raises ValueError when the engine cannot run or the file does not parse: the caller reads that
    as UNKNOWN, as it reads a SyntaxError from `ast_mutants`. `typescript` is a node_modules folder put first in
    the engine's NODE_PATH, which node reads only when no node_modules above the loader holds the package.
    """
    import _nowindow  # lazy: this module defines names only at import (see the docstring)
    if lines is not None and not set(lines):
        return []  # no line wanted: the engine would reject an empty list, and nothing could match
    node = shutil.which("node")
    if not node:
        raise ValueError("node is not on PATH")
    command = [node, JS_ENGINE, path]
    if lines is not None:
        command += ["--lines", ",".join(str(number) for number in sorted(set(lines)))]
    env = None
    if typescript:  # the engine's own env only: no suite inherits it
        rest = os.environ.get("NODE_PATH")
        env = dict(os.environ, NODE_PATH=typescript + (os.pathsep + rest if rest else ""))
    try:
        done = _nowindow.run(command, capture_output=True, text=True, encoding="utf-8",
                             stdin=subprocess.DEVNULL, hang=_nowindow.hang_seconds_default(), env=env)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ValueError("the JS engine did not run: %s" % error)
    if done.returncode != 0:
        raise ValueError(done.stderr.strip() or "the JS engine exited %d" % done.returncode)
    try:
        found = [(item["label"], item["text"]) for item in json.loads(done.stdout)]
    except (ValueError, KeyError, TypeError) as error:
        raise ValueError("the JS engine printed no mutant list: %s" % error)
    return _sample(found, limit, seed)


def changed_lines(repo: str, base: str, head: str, path: str) -> set:
    """The 1-based lines of `path` (repository-relative) that `head` adds or rewrites against `base`.
    A deleted line adds none. Raises ValueError when the diff cannot be read."""
    import _nowindow
    done = _nowindow.run(["git", "-C", repo, "diff", "-U0", "--no-color", "--no-ext-diff", "--no-renames",
                          base, head, "--", path], capture_output=True, text=True, encoding="utf-8",
                         stdin=subprocess.DEVNULL)
    if done.returncode != 0:
        raise ValueError("git diff failed: %s" % done.stderr.strip())
    lines = set()
    for hunk in re.finditer(r"^@@ -\S+ \+(\d+)(?:,(\d+))? @@", done.stdout, re.M):
        first = int(hunk.group(1))
        count = 1 if hunk.group(2) is None else int(hunk.group(2))
        lines.update(range(first, first + count))
    return lines


def classify_run(code, output: str, timed_out: bool) -> str:
    """One suite run: "pass", "assert" (a FAIL line, or an XCTest assertion, went red), "build" (red with no
    assertion and a compile or plugin error line), "crash" (red with none of those: a throw, an import error)
    or "timeout". Only "assert" is evidence a mutant was caught."""
    if timed_out:
        return "timeout"
    if code == 0:
        return "pass"
    if FAIL_LINE.search(output) or XCTEST_FAIL_LINE.search(output):
        return "assert"
    return "build" if SWIFT_BUILD_ERROR.search(output) else "crash"


_TAP_ENTRY = re.compile(r"^\s*(?:not ok|ok)\b|^\s*1\.\.\d|^\s*# Subtest:", re.M)
_ASSERT_MARK = re.compile(r"^\s*(?:code: 'ERR_ASSERTION'|name: 'AssertionError')", re.M)


def classify_node_tap(code, output: str, timed_out: bool) -> str:
    """One `node --test --test-reporter=tap` run: "pass", "assert" (an assertion went red: a `not ok`
    block has the keyed line `code: 'ERR_ASSERTION'` or `name: 'AssertionError'`), "crash" (any other
    red: an import error, a throw, an error text that only names AssertionError) or "timeout". Only "assert" is evidence a mutant was caught. A block runs from a test line to the
    next one, so an `ok` block that names an assertion (a test that expects one) does not count."""
    if timed_out:
        return "timeout"
    if code == 0:
        return "pass"
    starts = [m.start() for m in _TAP_ENTRY.finditer(output)] + [len(output)]
    for begin, end in zip(starts, starts[1:]):
        block = output[begin:end]
        if re.match(r"\s*not ok\b", block) and _ASSERT_MARK.search(block):
            return "assert"
    return "crash"


def split_suite(name: str):
    """A suite name is a file, or `file::family`: the file run with GUARD_FAMILY=family. Return (file, family or None)."""
    file, _sep, family = name.partition("::")
    return file, (family or None)


def run_suite_file(folder: str, rel: str, timeout: float = None, argv=None, classify=None, cwd=None,
                   stop=None, temp=None):
    """Run one suite from `folder`. Return (class, seconds). By default the suite is `python3 <rel>`
    read by `classify_run`. A replay passes `argv` (the whole command), `classify` (a function of
    (code, output, timed_out)) and `cwd` (a folder inside `folder`). The child gets its own process
    group (`run_in_group`): with no `timeout` only the hang stop ends it, and a `timeout` is a cap a
    caller passed. Output goes to a file: a grandchild that holds a pipe open would make a pipe read
    wait for it. `rel` may be `file::family` (see `split_suite`): the child gets
    GUARD_FAMILY=family. Any other suite runs with GUARD_FAMILY removed, since an inherited value would
    narrow its cases. `stop` is a `RunStop` that can end the run (see `run_in_group`), and `temp` a folder the
    child gets as its temp folder."""
    file, family = split_suite(rel)
    env = {k: v for k, v in os.environ.items()
           if not k.endswith("_UNDER_TEST") and k not in ("MUTATE_ONLY", "MUTATE_SHARD", "MUTATE_SINCE", "GUARD_FAMILY", "CASE_TIMES")}
    if family:
        env["GUARD_FAMILY"] = family
    # No bytecode: a mutant of the same size and second as the clean file would load the clean .pyc.
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    if temp:
        env.update(TMPDIR=temp, TEMP=temp, TMP=temp)
    command = argv or [sys.executable, os.path.join(folder, file)]
    started = time.time()
    code, output, timed_out = run_in_group(command, cwd or folder, timeout, env, stop=stop)
    return (classify or classify_run)(code, output, timed_out), time.time() - started


_LIVE_GROUPS = set()  # the Popen of each child running now, each its group's leader, so a signal can kill it
_LIVE_LOCK = threading.RLock()  # re-entrant: a signal handler runs on the main thread, which may hold it
_STOP = threading.Event()  # set by `request_stop`: no child starts after it
CUT = object()  # a mutant the budget cut: `_replay_in` scores it not_run and counts it in a note


class RunStop:
    """A stop for some runs only: `stop_runs` kills each child that carries it, and no later one starts."""

    def __init__(self):
        self.stopped = False
        self.procs = set()


class RunStopped(Exception):
    """`run_in_group` refused a start because its `RunStop` is set. No RuntimeError, so it never reads as `request_stop`."""


def stop_runs(stop: RunStop) -> None:
    with _LIVE_LOCK:
        stop.stopped = True
        for proc in list(stop.procs):
            _kill_group(proc.pid, proc)


_VERDICT = {}  # bin/verdict as a module, loaded once: its hang_wait is the one hang check


def run_in_group(command, cwd: str, timeout: float = None, env=None, stderr=None, beat: bool = True,
                 stop: RunStop = None):
    """Run `command` in its own process group and return (exit code, output, timed_out). Output goes to a file:
    a grandchild that holds a pipe open would make a pipe read wait for it. `stderr` None merges the error
    stream into the output; a file takes it apart. The child is registered while it runs, so `request_stop` kills it.

    With no `timeout`, the only stop is the hang stop: bin/verdict's `hang_wait`, at the N of
    `_nowindow.hang_seconds_default()`, which ends a child that prints nothing and uses no CPU for N seconds.
    A `timeout` in seconds is a cap a caller passed on purpose, and past it the group is killed. Either stop
    returns timed_out True. `beat` False keeps the wait's heartbeat lines off this process's stdout, for a caller
    whose stdout is a report. Raises RuntimeError once `request_stop` has been called, and RunStopped once
    `stop_runs(stop)` has."""
    import _nowindow  # lazy: this module defines names only at import (see the docstring)
    hang = 0
    if timeout is None:
        if "module" not in _VERDICT:
            _VERDICT["module"] = _nowindow.load_verdict()
        hang = _nowindow.hang_seconds_default()
        _nowindow.warm_job_api()  # Windows: the CPU read of the tree needs the job API before the child starts
    timed_out = False
    with tempfile.TemporaryFile() as log:
        extra = {"start_new_session": True} if os.name == "posix" else {}
        with _LIVE_LOCK:
            if _STOP.is_set():
                raise RuntimeError("the replay was stopped")
            if stop is not None and stop.stopped:
                raise RunStopped()
            proc = _nowindow.Popen(command, cwd=cwd, stdout=log, stderr=subprocess.STDOUT if stderr is None else stderr,
                                   stdin=subprocess.DEVNULL, env=env, **extra)
            _LIVE_GROUPS.add(proc)
            if stop is not None:
                stop.procs.add(proc)
        try:
            if timeout is not None:
                proc.wait(timeout=timeout)
            else:
                if hang:
                    _nowindow.put_in_job(proc)
                timed_out = _VERDICT["module"].hang_wait(proc, log, hang, beat=beat)[1] is not None
        except subprocess.TimeoutExpired:
            timed_out = True
            _kill_group(proc.pid, proc)
            proc.wait()
        finally:
            with _LIVE_LOCK:
                _LIVE_GROUPS.discard(proc)
                if stop is not None:
                    stop.procs.discard(proc)
        if timed_out:
            _kill_group(proc.pid, proc)  # a process the stop's tree walk missed may still hold the group
        log.seek(0)
        output = log.read().decode("utf-8", "replace")
    return proc.returncode, output, timed_out


def _kill_group(pid: int, proc) -> None:
    """Kill the child `proc` and what it started."""
    if os.name == "posix":
        _kill_group_posix(pid, proc)
    else:
        import _nowindow
        _nowindow.kill_tree_now(proc)  # the one home of the Windows tree kill and its ended-child check


def _kill_group_posix(pid: int, proc) -> None:
    """A process group outlives its leader, so it is killed after the child ended too."""
    try:
        os.killpg(pid, signal.SIGKILL)
    except OSError:
        proc.kill()


def request_stop() -> None:
    """Stop every child now and start no other: the handler of SIGTERM and SIGINT calls this, so the
    `finally` blocks of a replay can remove its checkouts."""
    with _LIVE_LOCK:
        _STOP.set()
        for proc in list(_LIVE_GROUPS):
            _kill_group(proc.pid, proc)


def clear_stop() -> None:
    _STOP.clear()


def _copy_scaffold(root: str, dest: str, repo_init: bool) -> None:
    """A copy of `root` a suite can run in. A suite that lists files through the repository needs one,
    so `repo_init` starts an empty repository: its `ls-files --others` then lists the copy."""
    import _nowindow
    shutil.copytree(root, dest, symlinks=True, ignore=shutil.ignore_patterns(*SCAFFOLD_SKIP))
    if repo_init:
        _nowindow.run(["git", "init", "-q", dest], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _write(path: str, text: str) -> None:
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


def score_target(root: str, target: str, tests, limit: int = 10, timeout=None, jobs=None,
                 repo_init: bool = True, seed: int = 0) -> dict:
    """Score the suites `tests` against mechanical mutants of `target`, both paths relative to `root`.

    Returns a row: file, status ("OK" or "UNKNOWN"), reason, made, killed, crashed, timeout, survived, rate
    (killed / made, None when UNKNOWN), killers {suite: mutants it killed}, silent [usable suites that
    killed none], unusable {suite: why}, unloaded [usable suites that stay green on a wholly broken copy
    of the target: they never loaded it]. See the report-mode comment above for what counts as a kill.
    """
    row = {"file": target, "status": "UNKNOWN", "reason": "", "made": 0, "killed": 0, "crashed": 0, "timeout": 0,
           "survived": 0, "rate": None, "killers": {}, "silent": [], "unusable": {},
           "unloaded": []}
    path = os.path.join(root, target)
    if not os.path.isfile(path):
        row["reason"] = "target file is missing"
        return row
    with open(path, encoding="utf-8", newline="") as handle:  # the line ends stay as the file holds them
        source = handle.read()
    try:
        mutants = ast_mutants(source, limit=limit, seed=seed)
    except (SyntaxError, ValueError) as error:
        row["reason"] = "parse error: %s" % error
        return row
    for rel in tests:
        if not os.path.isfile(os.path.join(root, split_suite(rel)[0])):
            row["unusable"][rel] = "missing"
    present = [rel for rel in tests if rel not in row["unusable"]]
    if not mutants:
        row["reason"] = "no mutant could be made"
        return row
    if not present:
        row["reason"] = "no suite file exists"
        return row

    jobs = jobs or job_count()
    work = tempfile.mkdtemp(prefix="mutate_report_")
    try:
        clean = os.path.join(work, "clean")
        _copy_scaffold(root, clean, repo_init)
        _write(os.path.join(clean, target), source)
        with ThreadPoolExecutor(max_workers=jobs) as pool:
            control = list(pool.map(lambda rel: run_suite_file(clean, rel, timeout), present))
        usable = []
        for rel, (kind, _seconds) in zip(present, control):
            if kind == "pass":
                usable.append(rel)
            else:
                row["unusable"][rel] = "not green on the clean source (%s)" % kind
        if not usable:
            row["reason"] = "no suite is green on the clean source"
            return row
        bound = timeout  # None: a suite ends only on the hang stop
        # A copy that raises on import: a suite that loads the target cannot stay green on it.
        broken = os.path.join(work, "broken")
        shutil.copytree(clean, broken, symlinks=True)
        _write(os.path.join(broken, target), 'raise RuntimeError("wholly broken copy of the target")\n')
        with ThreadPoolExecutor(max_workers=jobs) as pool:
            broken_kinds = list(pool.map(lambda rel: run_suite_file(broken, rel, bound)[0], usable))
        unloaded = [rel for rel, kind in zip(usable, broken_kinds) if kind == "pass"]
        row["unloaded"] = unloaded
        if len(unloaded) == len(usable):  # no suite is shown to load the file, so a rate would score suites that never ran it
            row["reason"] = "every usable suite stays green on a wholly broken copy of the file"
            return row

        def one(item):
            number, (_label, text) = item
            folder = os.path.join(work, "m%d" % number)
            shutil.copytree(clean, folder, symlinks=True)
            _write(os.path.join(folder, target), text)
            try:
                return {rel: run_suite_file(folder, rel, bound)[0] for rel in usable}
            finally:
                shutil.rmtree(folder, ignore_errors=True)

        with ThreadPoolExecutor(max_workers=jobs) as pool:
            outcomes = list(pool.map(one, enumerate(mutants)))
    finally:
        shutil.rmtree(work, ignore_errors=True)

    row["killers"] = {rel: 0 for rel in usable}
    for outcome in outcomes:
        kinds = set(outcome.values())
        for rel, kind in outcome.items():
            if kind == "assert":
                row["killers"][rel] += 1
        if "assert" in kinds:
            row["killed"] += 1
        elif "timeout" in kinds:
            row["timeout"] += 1
        elif kinds & NOT_RED_KINDS:
            row["crashed"] += 1
        else:
            row["survived"] += 1
    row["made"] = len(mutants)
    row["rate"] = row["killed"] / row["made"]
    row["silent"] = [rel for rel in usable if row["killers"][rel] == 0]
    row["unloaded"] = unloaded
    row["status"] = "OK"
    return row


def format_report(rows, gold=None) -> str:
    """The per-file table, the suites that were unusable, then the gold-standard line."""
    lines = ["%-28s %7s %6s %7s %7s %9s %5s  %s" % (
        "file", "mutants", "killed", "crashed", "timeout", "survived", "rate", "silent suites")]
    for row in rows:
        if row["status"] != "OK":
            lines.append("%-28s UNKNOWN (%s)" % (row["file"], row["reason"]))
            continue
        lines.append("%-28s %7d %6d %7d %7d %9d %4d%%  %s" % (
            row["file"], row["made"], row["killed"], row["crashed"], row["timeout"], row["survived"],
            round(row["rate"] * 100), ", ".join(row["silent"]) or "none"))
    for row in rows:
        for rel, why in sorted(row["unusable"].items()):
            lines.append("  unusable for %s: %s (%s)" % (row["file"], rel, why))
        for rel in row.get("unloaded", []):
            lines.append("  unloaded for %s: %s (green on a wholly broken copy of the file)" % (row["file"], rel))
    if gold is not None:
        lines.append("gold standard: %s" % gold)
    return "\n".join(lines)


# ---------------------------------------------------------------------------------------------------
# REPLAY MODE (step tci-6). The question: would the suites a past pull request changed have caught a
# wrong line in the product code that same pull request added? `python3 hooks/mutate_guard.py --replay
# <repo> --profile <name>` walks the last merged pull requests of a repository, makes mechanical
# mutants of the lines each one added (the engines above), and runs the suites it changed against each.
# Read on demand; no timer, no long-lived process, not a required CI job. The two counts of report
# mode hold here: a crash is not a kill, and a suite red on the clean source is not a killer.
# Cost per pull request: one control run per suite, one run per suite per mutant, one `git worktree`
# per job, one install per lockfile hash, install and link. Written: a temp folder of checkouts and one deps folder
# per lockfile hash, install and link, all removed at the end. The target repository is left as found. `--known-defects` runs the same
# installs in its own deps folder, each ended only by the hang stop. In the action
# that is a second install, because the `--changed` step removes its deps. A profile with a `select`
# adds, per pull request, one git read for each script path in its argv that the commit lacks, and one folder
# extract for a script that HEAD holds.
#
# A PROFILE says how one repository is read: {"code": regex of product files, "code_not": regex of
# files to leave out (optional), "tests": regex of suite files, "argv": the command with {suite} (the
# suite path from `cwd`) and {deps} (the install folder), "classify": a CLASSIFIERS name, "cwd": the folder
# the command runs in (optional), "install": argv, or a list of argv, run once per lockfile hash, install and link, with the
# lockfile beside it in the deps folder (None for no install), "lockfile": its path in the repository,
# "link": the folder the install makes, linked into each checkout beside the lockfile (None for none),
# "select": argv with the placeholders of hooks/select_words.py, run in a checkout at the pull request's commit, that prints the suites which
# test one product file (a changed suite is run on the mutants of that file only when its line is listed; a select
# that fails, or is missing, runs every changed suite and adds a row note; a line `all: <reason>` with no suite beside
# it does the same, and under `select_all` runs every suite at the commit). A part whose `code` is
# mutate_guard.NO_PRODUCT only lets an edited test file run, and readers of `select` leave it out.
# A script the argv names that the commit
# lacks is read from the clone's HEAD instead, with its whole folder, so the siblings it loads come along; the row
# names it. The commit's own copy wins. Only a part with a "/" is a script path: a bare command name resolves on
# PATH, so a bare root name such as `select.sh` is never served from HEAD; `./select.sh` is, with the whole tree,
# "suite_filter": {"paths": regex, "keep": a SUITE_FILTERS name} (optional); a changed file that "tests" matches
# and "paths" matches is a suite only when the filter reads its text as one,
# "sparse_skip": top folders left out of each checkout}. A profile of {"parts": {name: profile}} runs
# each part and keeps the rows that hold something. A part with "pick_only": True is skipped, and named on `progress`.
# Its `tests` still tells `--changed` why a file that only its suites reach is not scored.

PICK_ONLY_WHY = "its suites are pick_only"
OTHER_PART_WHY = "its suites are in parts that do not score it"

_MERGE_SUBJECT = re.compile(r"^Merge pull request #(\d+) from ")
_ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
_PW_FAILURE = re.compile(r"^\s*\d+\) .* ─{3,}\s*$", re.M)
_PW_NOT_ASSERT = re.compile(r"Test timeout of|has been closed")
_PW_FRAME = re.compile(r"^\s*(?:>\s*)?\d+ \|", re.M)
_PW_ASSERT = re.compile(r"\bexpect\((?:received|locator|page|response)\)|AssertionError|ERR_ASSERTION")


def classify_playwright(code, output: str, timed_out: bool) -> str:
    """One `playwright test` run: "pass", "assert" (the error text of a failure block, before its source
    frame, holds an `expect(received)` matcher line or an AssertionError), "crash" (any other red: a load error, a throw, no test found) or
    "timeout". Only "assert" is evidence a mutant was caught."""
    if timed_out:
        return "timeout"
    if code == 0:
        return "pass"
    text = _ANSI.sub("", output)
    starts = [m.start() for m in _PW_FAILURE.finditer(text)] + [len(text)]
    for begin, end in zip(starts, starts[1:]):
        block = text[begin:end]
        frame = _PW_FRAME.search(block)
        # The error text ends where the source frame starts. The frame quotes the line that stood when
        # the error was thrown, so an `expect(page)` in it is no evidence of an assertion.
        error = block[:frame.start()] if frame else block
        # A timeout or a closed target reads red first: a web-first matcher that timed out prints its own
        # `expect(...)` error after the timeout line, and that is no assertion about the mutant.
        if not _PW_NOT_ASSERT.search(error) and _PW_ASSERT.search(error):
            return "assert"
    return "crash"


CLASSIFIERS = {"fail_line": classify_run, "node_tap": classify_node_tap, "playwright": classify_playwright}


def _git(repo: str, *args, binary: bool = False, stdin=None):
    """One git read or write on `repo`. Returns stdout. Raises ValueError on a nonzero exit."""
    import _nowindow
    done = _nowindow.run(["git", "-C", repo] + list(args), capture_output=True, input=stdin,
                         stdin=None if stdin is not None else subprocess.DEVNULL)
    if done.returncode != 0:
        raise ValueError("git %s failed: %s" % (args[0], done.stderr.decode("utf-8", "replace").strip()))
    return done.stdout if binary else done.stdout.decode("utf-8", "replace")


def _parse_merge(subject: str, body: str):
    """(number, title) of a GitHub pull request merge commit, or None for any other commit. The title is
    the first line of the body, as GitHub writes it."""
    found = _MERGE_SUBJECT.match(subject)
    if not found:
        return None
    lines = [line.strip() for line in body.splitlines() if line.strip()]
    return int(found.group(1)), (lines[0] if lines else "")


def merged_prs(repo: str, branch: str, count: int):
    """The newest `count` pull requests merged on `branch`'s first-parent line, newest first, as
    [(merge sha, number, title)]. A merge that is not a pull request merge, and a pull request merge
    inside a branch (a second parent), is left out."""
    text = _git(repo, "log", "--first-parent", "--merges", "--format=%H%x1f%s%x1f%b%x1e", branch)
    found = []
    for record in text.split("\x1e"):
        fields = record.strip("\n").split("\x1f")
        if len(fields) != 3:
            continue
        parsed = _parse_merge(fields[1], fields[2])
        if parsed:
            found.append((fields[0], parsed[0], parsed[1]))
    return found[:count]


def _pr_of(repo: str, sha: str):
    """(number, title) of the pull request that `sha` merged. 0 and the subject for any other commit."""
    text = _git(repo, "log", "-1", "--format=%s%x1f%b", sha)
    subject, _, body = text.partition("\x1f")
    return _parse_merge(subject, body) or (0, subject.strip())


def _changed_files(repo: str, base: str, head: str):
    """{path: status letter} for each file `head` changes against `base`. A rename reads as a delete and an add."""
    text = _git(repo, "diff", "--name-status", "-z", "--no-renames", "--no-ext-diff", base, head)
    tokens = text.split("\0")
    return {tokens[i + 1]: tokens[i][:1] for i in range(0, len(tokens) - 1, 2)}


_PROGRESS_NAMES = itertools.count(1)  # one name per progress line, across every pull request of a run


def _line_of(label: str) -> int:
    found = re.match(r"L(\d+)\b", label)
    return int(found.group(1)) if found else 0


def _file_at(repo: str, sha: str, path: str) -> bytes:
    return _git(repo, "show", "%s:%s" % (sha, path), binary=True)


def defines_checks(text: str) -> bool:
    """True when the module assigns CHECKS at its top level. Read from the parse tree, so a CHECKS line in a
    docstring, a comment or a string is not one. A module that does not parse is a suite: its run crashes, and
    a crash is a row, where a dropped file is silence."""
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return True
    for node in tree.body:
        if isinstance(node, ast.Assign):
            targets = node.targets
        else:
            targets = [node.target] if isinstance(node, ast.AnnAssign) else []
        if any(isinstance(target, ast.Name) and target.id == "CHECKS" for target in targets):
            return True
    return False


SUITE_FILTERS = {"defines_checks": defines_checks}


def _is_suite(repo: str, sha: str, profile: dict, path: str) -> bool:
    return _passes_filter(profile, path, lambda: _file_at(repo, sha, path))


def _passes_filter(profile: dict, path: str, read) -> bool:
    """Whether `profile`'s `suite_filter` reads `path` as a suite. `read()` gives the file's bytes."""
    rule = profile.get("suite_filter")
    if not rule or not re.search(rule["paths"], path):
        return True
    try:
        text = read().decode("utf-8")
    except UnicodeDecodeError:
        return True
    return SUITE_FILTERS[rule["keep"]](text)


def _ensure_deps(repo: str, sha: str, profile: dict, deps_root: str):
    """The install folder for `sha`'s lockfile: (folder or None, why it is unusable). The install runs once
    per lockfile hash, install argv and link under `deps_root`, with the lockfile (and its package.json) beside it.
    Two parts with one lockfile and one install share a folder; a different install gets its own."""
    install = profile.get("install")
    if not install:
        return None, ""
    lock = profile.get("lockfile", "package-lock.json")
    try:
        data = _file_at(repo, sha, lock)
    except ValueError:
        return None, "no lockfile %s at this commit" % lock
    key = hashlib.sha1(data + json.dumps([install, profile.get("link", "node_modules")]).encode("utf-8"))
    folder = os.path.join(deps_root, key.hexdigest()[:16])
    if os.path.exists(os.path.join(folder, "DONE")):
        return folder, ""
    os.makedirs(folder, exist_ok=True)
    _write(os.path.join(folder, os.path.basename(lock)), data.decode("utf-8", "replace"))
    sibling = os.path.join(os.path.dirname(lock), "package.json")
    try:
        _write(os.path.join(folder, "package.json"), _file_at(repo, sha, sibling).decode("utf-8", "replace"))
    except ValueError:
        pass
    why = _install_once(folder, install if isinstance(install[0], (list, tuple)) else [install])
    return (None, why) if why else (folder, "")


def _install_once(folder: str, steps) -> str:
    """Run the install `steps` in `folder`, once: "" or why it is unusable, kept in its DONE or FAILED mark."""
    failed, done_mark = os.path.join(folder, "FAILED"), os.path.join(folder, "DONE")
    if os.path.exists(done_mark):
        return ""
    if os.path.exists(failed):
        with open(failed, encoding="utf-8") as handle:
            return handle.read()
    for step in steps:
        argv = [part.replace("{deps}", folder) for part in step]
        try:
            code, output, timed_out = run_in_group(argv, folder)
            if timed_out:
                why = "install was stopped on a hang"
            else:
                why = "" if code == 0 else "install exited %d: %s" % (code, " ".join(output.split())[-300:])
        except OSError as error:
            why = "install did not run: %s" % error
        if why:
            _write(failed, why)
            return why
    _write(done_mark, "ok")
    return ""


def _make_checkout(repo: str, sha: str, dest: str, skip, overrides: dict, deps, profile: dict) -> None:
    """A detached worktree of `repo` at `sha` in `dest`, without the top folders in `skip`, holding
    `overrides` ({path: text}) and the install folder linked in beside the lockfile. The checkout is
    written from the index, so a sparse skip changes no setting of the repository."""
    _git(repo, "-c", "core.hooksPath=%s" % os.devnull, "worktree", "add", "-q", "--detach", "--no-checkout",
         dest, sha)
    _git(dest, "read-tree", sha)
    names = _git(dest, "ls-files", "-z").split("\0")
    keep = [name for name in names if name and name.split("/")[0] not in skip]
    _git(dest, "checkout-index", "-z", "--stdin", stdin="\0".join(keep).encode("utf-8") + b"\0")
    for path, text in overrides.items():
        _write(os.path.join(dest, path), text)
    _link_deps(dest, deps, profile)


def _same_path(found: str, target: str) -> bool:
    """True when `found`, a link's read-back, names `target`. Windows reads an absolute link back with the extended-length
    prefix, which the link was not made with, and a Windows name folds case and separators. So the prefix goes first on
    Windows, then both sides are normcased. On POSIX the prefix never occurs and normcase does nothing."""
    if os.name == "nt" and found.startswith("\\\\?\\"):
        found = found[4:]
    return os.path.normcase(found) == os.path.normcase(target)


def _link_deps(dest: str, deps, profile: dict) -> None:
    """Link the install folder `deps` into checkout `dest` beside the profile's lockfile, as `link`. Nothing to link for no
    folder or no `link`. A link already there to the same target stays: two parts with one lockfile and one install share one
    folder. Any other path at the link name (a tracked file or folder, another target) raises OSError naming it."""
    link_name = profile.get("link", "node_modules")
    if deps and link_name:
        link = os.path.join(dest, os.path.dirname(profile.get("lockfile", "package-lock.json")), link_name)
        target = os.path.join(deps, link_name)
        if os.path.lexists(link):
            from tree_export import is_link  # lazy: this module defines names only at import (see the docstring)
            if is_link(link) and _same_path(os.readlink(link), target):
                return
            raise OSError("%s exists and is not a link to %s" % (link, target))
        os.makedirs(os.path.dirname(link), exist_ok=True)
        from tree_export import link_dir  # lazy: this module defines names only at import (see the docstring)
        link_dir(target, link)
        _LINKS.setdefault(dest, []).append(link)  # _drop_checkout unlinks each before any recursive delete


_LINKS = {}  # checkout path -> the dependency links _link_deps made in it


def _drop_checkout(repo: str, dest: str) -> None:
    """Remove the checkout. Each dependency link goes first, as a link (link_dir's contract): a recursive delete that met one
    would empty the shared install. When a link stays, nothing is deleted and the checkout stays."""
    from tree_export import unlink_dir  # lazy: this module defines names only at import (see the docstring)
    if not all([unlink_dir(link) for link in _LINKS.get(dest, [])]):  # a list, so every link is tried
        return
    _LINKS.pop(dest, None)
    try:
        _git(repo, "worktree", "remove", "--force", dest)
    except ValueError:
        shutil.rmtree(dest, ignore_errors=True)
        try:
            _git(repo, "worktree", "prune")
        except ValueError:
            pass


def _replay_row(repo: str, sha: str) -> dict:
    number, title = _pr_of(repo, sha)
    return {"pr": number, "sha": sha, "title": title, "status": "UNKNOWN", "reason": "", "made": 0,
            "killed": 0, "crashed": 0, "timeout": 0, "survived": 0, "not_run": 0, "survivors": [], "not_run_at": [],
            "not_scored_at": [], "unusable": {}, "skipped": {}, "notes": []}


def edited_suites(repo: str, sha: str, profile: dict, files: dict) -> list:
    """The suites of `profile` among `files` ({path: status}, as `_changed_files` reads them) that `sha` still
    holds, sorted. A deleted file is none. A `pick_only` part names none, since its suites run nowhere."""
    if profile.get("pick_only"):
        return []
    tests_re = re.compile(profile["tests"])
    suites = sorted(p for p, s in files.items() if s != "D" and tests_re.search(p))
    return [p for p in suites if _is_suite(repo, sha, profile, p)]


def suite_command(profile: dict, suite: str, folder) -> list:
    """The argv that runs `suite` under `profile`, with `folder` as the install folder. The caller runs it in the
    profile's `cwd`. `suite` may be `file::family` (`split_suite`): the argv names the file."""
    suite, cwd_rel = split_suite(suite)[0], profile.get("cwd", "")
    rel = os.path.relpath(suite, cwd_rel) if cwd_rel else suite
    return [part.replace("{suite}", rel).replace("{deps}", folder or "") for part in profile["argv"]]


def replay_pr(repo: str, sha: str, profile: dict, limit: int, seed: int = 0, suite_timeout: float = None,
              jobs=None, deps=None, pr_budget=None, progress=None, base=None, select_all: bool = False,
              wall_deadline: bool = False) -> dict:
    """Score the suites the pull request merged at `sha` changed against mechanical mutants of the product
    lines it added. Returns a row: pr, sha, title, status ("OK", "UNKNOWN", "NO_PRODUCT" for no product
    file changed, "NO_TESTS" for product code with no suite changed), reason, made, killed, crashed,
    survived, not_run, survivors [(path, line, label)], unusable {suite: why}, skipped {file: why},
    notes [text]. `made` counts every mutant, so killed + crashed + timeout + survived + not_run == made.
    `no_run_cause` is set only when no mutant ran because the run stopped first (the diff could not be read, no mutant
    could be made of a file that does not parse, the checkout or the install was refused, or the replay raised): it
    holds the cause, and `--changed` exits 1 on it.
    A mutant is not_run when no changed suite reaches its file (the profile's `select`), or when the
    `pr_budget` seconds, counted from the start of this call, had passed before it started. It is never
    a survivor. `progress(line)`, when given, gets one line as each mutant finishes.
    `deps` is a folder shared by many calls, for the installs; None makes one and removes it.
    A run is read as in report mode: only an assertion kills, and an unusable suite is not a killer. Without
    `select_all`, each suite runs on the clean source before any mutant. With it, a suite runs clean only after it went
    red on a mutant, the (mutant, suite) pairs run side by side in `suite_order`, a mutant's first confirmed kill stops
    its other suites, and `progress` also gets one line for each suite run and each clean run.
    `base` is the commit the added lines are read against (default: the first parent of `sha`), so a
    change that is no merge commit can be scored from its merge base. `select_all` (the `--changed` mode)
    runs, on the mutants of each file, every suite the profile's `select` lists for it, changed or not;
    a change with no suite is then no NO_TESTS row, and a mutant no suite reaches is not_run, with its
    line in `not_run_at`. A file whose listed suites are all in other parts (the profile's `others`, which
    `replay_profile` sets) is not scored: its mutants are not_run, and each is in `not_scored_at` as (path,
    line, label, why), not in `not_run_at`. Without `select_all`, only changed suites run.
    `wall_deadline` makes `pr_budget` a wall deadline: when it passes, the suites still running are killed
    (`request_stop`), and each mutant they ran is not_run, never crashed or survived. A note counts the
    mutants the budget cut. The stop is cleared on the way out. Without it, a running mutant is let finish."""
    started = time.time()
    row = _replay_row(repo, sha)
    code_re = re.compile(profile["code"])
    not_re = re.compile(profile["code_not"]) if profile.get("code_not") else None
    base = base or "%s^1" % sha
    try:
        files = _changed_files(repo, base, sha)
    except ValueError as error:
        row["reason"] = "cannot read the diff: %s" % error
        row["no_run_cause"] = row["reason"]
        return row
    code = sorted(p for p, s in files.items() if s != "D" and code_re.search(p) and not (not_re and not_re.search(p)))
    suites = edited_suites(repo, sha, profile, files)
    if not code:
        row["status"] = "NO_PRODUCT"
        return row
    if not suites and not select_all:
        row["status"] = "NO_TESTS"
        return row

    own = tempfile.mkdtemp(prefix="mutate_replay_")
    try:
        return _replay_in(repo, sha, profile, row, code, suites, base, own, limit, seed, suite_timeout,
                          jobs or job_count(), deps or os.path.join(own, "deps"),
                          None if pr_budget is None else started + pr_budget, progress, select_all, wall_deadline)
    finally:
        shutil.rmtree(own, ignore_errors=True)


def _head_copy(repo: str, rel: str, own: str):
    """The absolute path of repo-relative file `rel` as the clone's HEAD holds it, extracted into `own` with its whole
    folder so a sibling it loads from beside itself is there too; None when HEAD has no such file. `git archive`
    leaves out an export-ignore sibling, and a symlinked sibling is not copied."""
    import io
    import tarfile
    try:
        archive = _git(repo, "archive", "HEAD", "--", os.path.dirname(rel) or rel, binary=True)
    except ValueError:
        return None
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        for member in tar.getmembers():
            if member.isfile():
                target = os.path.join(own, member.name)
                os.makedirs(os.path.dirname(target), exist_ok=True)
                with open(target, "wb") as handle:
                    handle.write(tar.extractfile(member).read())
    found = os.path.join(own, rel)
    return found if os.path.isfile(found) else None


def _select_suites(profile: dict, dest: str, path: str, suites, timeout: float = None, head=None,
                   said_all: set = None, elsewhere: dict = None):
    """The changed `suites` that the profile's `select` lists for product file `path`, run in checkout `dest`:
    (suites or None, note). None means no list: select is missing from the profile, failed, or printed a line
    `all: <reason>` and named no suite beside it (it cannot tell). An `all:` line beside named suites leaves the list
    standing. The note says why for a failure and for each `all:` line. An `all:` that gives no list adds `path` to
    `said_all`.
    With `suites` None, no `all:` line and no suite named, a listed file that `dest` holds and that is a suite of
    another part (the profile's `others`, those parts: its `tests` match, and its `suite_filter` keeps it) puts `path`
    in `elsewhere` with the why: PICK_ONLY_WHY when a pick_only part holds every such name, else OTHER_PART_WHY.
    A suite name is a line of the output; any other line is ignored. A line may be `file::family`
    (`split_suite`): the regex and the file check read its file part. With `suites` None, every listed line that the
    profile's `tests` regex matches and `dest` holds is a suite, changed or not. Otherwise a changed file is chosen by
    its own line, and by each family line listed for it.
    `head(part)` serves a select argv part that has a "/" and no `{` and that `dest` lacks (a script the commit
    lacks): the absolute path of the copy at the clone's HEAD, or None. A bare command name is left to PATH.
    The run stays in `dest`."""
    select = profile.get("select")
    if not select:
        return None, ""
    argv = [head(part) or part if head and "/" in part and "{" not in part
            and not os.path.exists(os.path.join(dest, part)) else part for part in select]
    argv = select_argv(argv, path)
    try:
        code, output, timed_out = run_in_group(argv, dest, timeout)
    except OSError as error:
        return None, "%s: select did not run (%s), every changed suite runs" % (path, error)
    if timed_out or code != 0:
        return None, "%s: select %s, every changed suite runs" % (path, "timed out" if timed_out else "exited %d" % code)
    listed = {line.strip() for line in output.splitlines()}
    # `all::family` is a family line of a file named `all`, not the picker's `all:` answer
    cannot_tell = sorted(line for line in listed if line.startswith("all:") and not line.startswith("all::"))
    note = ""
    if cannot_tell or suites is None:  # the suites the answer names, changed or not
        named = sorted(name for name in listed if name and re.search(profile["tests"], split_suite(name)[0])
                       and os.path.isfile(os.path.join(dest, split_suite(name)[0])))
    if cannot_tell:
        said = "%s: select said `%s`" % (path, "`, `".join(cannot_tell))
        if not named:  # no list beside it: the picker cannot tell, so every test
            if said_all is not None:
                said_all.add(path)
            return None, "%s, every %s runs" % (said, "test" if suites is None else "changed suite")
        note = "%s, the suites it lists stand" % said  # a list beside it is the answer
    if suites is None:
        others = profile.get("others", ())
        if not named and elsewhere is not None:
            def holders(suite):
                file = os.path.join(dest, suite)
                return [other for other in others if os.path.isfile(file) and re.search(other["tests"], suite)
                        and _passes_filter(other, suite, lambda: pathlib.Path(file).read_bytes())]

            held = [holders(split_suite(name)[0]) for name in listed if name]
            held = [parts for parts in held if parts]
            if held:
                pick = all(any(other.get("pick_only") for other in parts) for parts in held)
                elsewhere[path] = PICK_ONLY_WHY if pick else OTHER_PART_WHY
        return named, note
    chosen = []
    for suite in suites:
        if suite in listed:
            chosen.append(suite)
        # a changed file that the select lists by family: each of its `file::family` lines
        chosen.extend(sorted(name for name in listed if split_suite(name)[1] and split_suite(name)[0] == suite))
    return chosen, note


NAME_WORDS_DROPPED = re.compile(r"tests?|unit|spec|selftest|t\d+")  # words that say "suite" and name no subject
RUN_WORDS = {"pass": "green", "assert": "red", "crash": "crashed", "build": "build error", "timeout": "timeout"}


def _name_words(rel: str) -> set:
    stem = os.path.splitext(os.path.basename(rel))[0].lower()
    return {word for word in re.split(r"[^a-z0-9]+", stem) if word and not NAME_WORDS_DROPPED.fullmatch(word)}


def suite_order(path: str, suites, changed, read) -> list:
    """`suites` in the order the `--changed` mode runs them against mutants of `path`, to meet a kill early with no run
    up front: the suite named after the file, then the others, and last a suite whose text (`read(file)`) names at least
    half of the other files listed. Within each, the larger share of name words in common, then a changed suite, then
    the name."""
    wanted = _name_words(path)
    files = {split_suite(suite)[0] for suite in suites}

    def key(suite):
        file = split_suite(suite)[0]
        words = _name_words(file)
        rank = 1
        if wanted and words == wanted:
            rank = 0
        else:
            others = files - {file}
            if others:
                text = read(file)
                if 2 * sum(os.path.basename(other) in text for other in others) >= len(others):
                    rank = 2
        share = len(words & wanted) / len(words | wanted) if words | wanted else 0
        return rank, -share, suite not in changed, suite

    return sorted(suites, key=key)


def _progress_name() -> str:
    """A name in letters for one progress line: the hang stop ignores numbers, so like lines would read as one repeating."""
    return str(next(_PROGRESS_NAMES)).translate(str.maketrans("0123456789", "ghijklmnop"))


def _replay_in(repo, sha, profile, row, code, suites, base, own, limit, seed, suite_timeout, jobs, deps,
               deadline=None, progress=None, select_all=False, wall_deadline=False):
    """The body of `replay_pr`, inside the temp folder `own`."""
    clean = {}  # path -> the text a clean run holds: the file as the commit holds it
    found, parse_errors = [], {}
    typescript = None  # asked once, at the first non-Python file with a changed line
    for path in code:
        try:
            text = _file_at(repo, sha, path).decode("utf-8")
            lines = changed_lines(repo, base, sha, path)
            if path.endswith(".py"):
                clean[path] = text
                made = ast_mutants(text, lines=lines)
            else:
                scratch = os.path.join(own, "src", path)
                os.makedirs(os.path.dirname(scratch), exist_ok=True)
                with open(scratch, "w", encoding="utf-8", newline="") as handle:
                    handle.write(text)
                clean[path] = text
                if lines and typescript is None:
                    typescript = _typescript_dir(repo, sha, profile, deps)
                folder, why = typescript if lines else (None, "")
                if why:
                    parse_errors[path] = "no typescript package: %s" % why
                    continue
                made = js_mutants(scratch, lines=lines, typescript=folder)
        except UnicodeDecodeError as error:
            parse_errors[path] = "not UTF-8: %s" % error
            continue
        except (SyntaxError, ValueError) as error:
            parse_errors[path] = "parse error: %s" % ((str(error).strip().splitlines() or [type(error).__name__])[0])
            continue
        found.extend((path, label, mutated) for label, mutated in made)
    row["skipped"] = parse_errors
    if not found:
        reasons = sorted(set(parse_errors.values()))
        row["reason"] = ("%s; no mutant could be made" % "; ".join(reasons) if reasons
                         else "no mutant on the lines the pull request added")
        if reasons:  # the files did not parse: no mutant ran because none could be made
            row["no_run_cause"] = row["reason"]
            row["cause_in_skipped"] = True  # the skipped files are the whole cause
        return row
    mutants = _sample(found, limit, seed)

    folder, why = _ensure_deps(repo, sha, profile, deps)
    if why:
        row["reason"] = why
        row["no_run_cause"] = why
        return row
    cwd_rel = profile.get("cwd", "")
    classify = CLASSIFIERS[profile["classify"]]

    # `--changed` sizes its checkouts by its (mutant, suite) pairs, known only after `select` ran in the first one.
    count = 1 if select_all else max(1, min(jobs, max(len(suites), len(mutants))))
    spare = queue.Queue()
    made_dirs = []
    checkout_lock = threading.Lock()  # git's own worktree list takes one writer at a time

    def new_checkout():
        with checkout_lock:
            dest = os.path.join(own, "w%d" % len(made_dirs))
            made_dirs.append(dest)
            _make_checkout(repo, sha, dest, set(profile.get("sparse_skip", [])), clean, folder, profile)
        return dest

    def add_checkouts(wanted):
        try:
            while len(made_dirs) < wanted:
                spare.put(new_checkout())
        except (ValueError, OSError) as error:
            row["reason"] = "checkout failed: %s" % error
            row["no_run_cause"] = row["reason"]
            return False
        return True

    try:
        if not add_checkouts(count):
            return row

        def borrow(work):
            dest = spare.get()
            try:
                return work(dest)
            finally:
                spare.put(dest)

        def run_one(dest, suite, bound, **options):
            return run_suite_file(dest, suite, bound, argv=suite_command(profile, suite, folder), classify=classify,
                                  cwd=os.path.join(dest, cwd_rel), **options)

        # The suites that `select` lists for each file. None for a file means no list (no select, or it failed): the
        # changed suites run. With `select_all` the listed suites are the ones to run.
        changed = list(suites)
        paths = sorted({mutant[0] for mutant in mutants})
        head_copies = {}  # select argv part -> its copy at HEAD (None when HEAD has none), read once per replay

        def head(part):
            if part not in head_copies:
                head_copies[part] = _head_copy(repo, part, os.path.join(own, "head"))
                if head_copies[part]:
                    row["notes"].append("%s: missing at the commit, read from HEAD" % part)
            return head_copies[part]

        listed_by, said_all, elsewhere = {}, set(), {}
        for path in paths:
            listed, note = borrow(lambda dest: _select_suites(profile, dest, path, None if select_all else changed,
                                                              suite_timeout, head, said_all, elsewhere))
            if note:
                row["notes"].append(note)
            listed_by[path] = listed
        if select_all:
            if said_all:  # an `all:` answer: every suite the commit holds, changed or not
                held = _git(repo, "ls-tree", "-r", "-z", "--name-only", sha).split("\0")
                every = edited_suites(repo, sha, profile, {name: "A" for name in held if name})
                listed_by.update({path: every for path in said_all})
            suites = sorted({name for path in paths for name in (changed if listed_by[path] is None
                                                                  else listed_by[path])})
        else:
            # A changed file that `select` lists by family runs as those family lines, not whole: a plain run of it is
            # no suite of any file, unless some file lists it plain or has no list.
            lines = {name for path in paths for name in (listed_by[path] or []) if split_suite(name)[1]}
            covered = {split_suite(name)[0] for name in lines}
            whole = {suite for suite in changed if suite not in covered
                     or any(listed_by[path] is None or suite in listed_by[path] for path in paths)}
            if lines:
                suites = sorted(whole | lines)

        # `--replay` runs every suite on the clean source first, so it knows the usable ones and the quickest. The
        # `--changed` mode takes every suite as usable and runs one clean only after it went red on a mutant.
        if select_all:
            usable = suites
        else:
            with ThreadPoolExecutor(max_workers=count) as pool:
                control = list(pool.map(lambda suite: borrow(lambda dest: run_one(dest, suite, suite_timeout)), suites))
            usable = []
            for suite, (kind, seconds) in zip(suites, control):
                if kind == "pass":
                    usable.append((seconds, suite))
                else:
                    row["unusable"][suite] = "not green on the clean source (%s)" % kind
            if not usable:
                row["reason"] = "no suite is green on the clean source"
                return row
            usable = [suite for _seconds, suite in sorted(usable)]  # the quickest first: the first assertion ends a mutant

        def read(file):
            try:
                with open(os.path.join(made_dirs[0], file), encoding="utf-8", errors="replace") as handle:
                    return handle.read()
            except OSError:
                return ""

        def unreached(path):
            who = "suite" if select_all else "changed suite"
            row["notes"].append("%s: %s" % (path, "no %s reaches it" % who if not listed_by[path] else
                                            "the %ss that reach it are unusable" % who))

        # The suites to run on the mutants of each file: the usable suites that `select` lists for it, or the usable
        # changed ones when there is no list. A file no usable suite reaches gets none: its mutants are not_run.
        allowed = {}
        for path in paths:
            listed = listed_by[path]
            allowed[path] = [suite for suite in usable if suite in (changed if listed is None else listed)]
            if select_all:
                allowed[path] = suite_order(path, allowed[path], changed, read)
            if listed is None:
                continue
            if path in elsewhere:
                row["notes"].append("%s: %s, not scored" % (path, elsewhere[path]))
            elif not allowed[path]:
                unreached(path)

        expired = threading.Event()  # set by the deadline timer, after it has stopped the live suites
        progress_lock = threading.Lock()  # print writes text and newline apart, so workers' lines would interleave

        def say_mutant(path, label, kinds):
            verdict = ("killed" if "assert" in kinds else "timeout" if "timeout" in kinds
                       else "crashed" if kinds & NOT_RED_KINDS else "survived")
            with progress_lock:
                progress("  #%d mutant %s %s  %s:%d %s"
                         % (row["pr"], _progress_name(), verdict, path, _line_of(label), label))

        def passed_deadline():
            return deadline is not None and (time.time() > deadline or expired.is_set())

        def score(dest, mutant):
            path, label, text = mutant
            if not allowed[path]:
                return None
            if passed_deadline():
                return CUT
            _write(os.path.join(dest, path), text)
            try:
                kinds = set()
                for suite in allowed[path]:
                    kind = run_one(dest, suite, suite_timeout)[0]
                    kinds.add(kind)
                    if kind == "assert":
                        break
            except RuntimeError:  # `run_in_group` refuses a start after `request_stop`
                if expired.is_set():
                    return CUT
                raise
            finally:
                _write(os.path.join(dest, path), clean[path])
            if "assert" not in kinds and expired.is_set():
                return CUT  # the deadline killed a suite part way: its exit says nothing about the mutant
            if progress:
                say_mutant(path, label, kinds)
            return kinds

        # `--changed`: one task for each (mutant, suite) pair. `count` mutants at a time take their suites in order, so
        # a core with no mutant of its own runs the next suite of an open one.
        def spread():
            pairs = sorted((number // count, rank, number, suite) for number, mutant in enumerate(mutants)
                           for rank, suite in enumerate(allowed[mutant[0]]))
            states = [{"stop": RunStop(), "results": {}, "started": False, "killed": False, "cut": False,
                       "left": len(allowed[mutant[0]])} for mutant in mutants]
            clean_locks = {suite: threading.Lock() for suite in suites}
            clean_kinds = {}
            state_lock = threading.Lock()
            done = [0]

            def run_suite(dest, suite, **options):
                temp = tempfile.mkdtemp(prefix="t", dir=own)
                try:
                    return run_one(dest, suite, suite_timeout, temp=temp, **options)
                finally:
                    shutil.rmtree(temp, ignore_errors=True)

            def renew(box):
                """A new checkout in place of `box[0]`. A suite that failed or was killed runs no clean-up, so what it
                left there can turn a later run red. The new one is made first: a refused checkout must not leave the
                queue empty."""
                old, box[0] = box[0], new_checkout()
                with checkout_lock:
                    _drop_checkout(repo, old)

            def clean_run(box, suite):
                """The kind of `suite` on the clean source, run once in the checkout `box[0]`, which must be unused since
                its last failed run. None when the deadline ended the run."""
                with clean_locks[suite]:
                    if suite not in clean_kinds:
                        try:
                            kind, seconds = run_suite(box[0], suite)
                        except RuntimeError:
                            if expired.is_set():
                                return None
                            raise
                        if kind != "pass" and expired.is_set():
                            return None
                        clean_kinds[suite] = kind
                        if kind != "pass":
                            renew(box)
                            row["unusable"][suite] = "not green on the clean source (%s)" % kind
                        if progress:
                            with progress_lock:
                                progress("  clean run %s: %s  %s, %.1fs"
                                         % (_progress_name(), RUN_WORDS[kind], suite, seconds))
                    return clean_kinds[suite]

            def pair(box, number, suite):
                path, label, text = mutants[number]
                state = states[number]
                with state_lock:
                    if state["killed"] or suite in row["unusable"]:
                        return
                    if not state["started"] and passed_deadline():
                        state["cut"] = True
                        return
                    state["started"] = True
                _write(os.path.join(box[0], path), text)
                try:
                    kind, seconds = run_suite(box[0], suite, stop=state["stop"])
                except RunStopped:
                    return
                except RuntimeError:  # `run_in_group` refuses a start after `request_stop`
                    if expired.is_set():
                        state["cut"] = True
                        return
                    raise
                finally:
                    _write(os.path.join(box[0], path), clean[path])
                stopped = state["stop"].stopped
                if progress:
                    with state_lock:
                        left = len(pairs) - done[0] - 1
                    with progress_lock:
                        progress("  suite run %s: %s  %s  on %s:%d, %.1fs, %d of %d runs left"
                                 % (_progress_name(), "stopped" if stopped else RUN_WORDS[kind], suite, path,
                                    _line_of(label), seconds, left, len(pairs)))
                if stopped or kind != "pass":
                    renew(box)  # before any clean run, and before the next mutant takes this checkout
                if stopped:
                    return
                if kind != "pass":
                    if state["killed"]:
                        return
                    green = clean_run(box, suite)
                    if green is None or (kind != "assert" and expired.is_set()):
                        state["cut"] = True  # the deadline killed a run: it says nothing about the mutant
                        return
                    if green != "pass":
                        return
                state["results"][suite] = kind
                if kind == "assert":
                    state["killed"] = True
                    stop_runs(state["stop"])

            def task(item):
                _group, _rank, number, suite = item

                box = [spare.get()]
                try:
                    pair(box, number, suite)
                finally:
                    spare.put(box[0])  # `pair` may have put a new checkout in place of the one it took
                state = states[number]
                with state_lock:
                    done[0] += 1
                    state["left"] -= 1
                    finished = not state["left"]
                if finished and progress:
                    kinds = outcome(number)
                    if kinds is not None and kinds is not CUT:
                        say_mutant(mutants[number][0], mutants[number][1], kinds)

            def outcome(number):
                state = states[number]
                if state["killed"]:
                    return {"assert"}
                if state["cut"]:
                    return CUT
                return {kind for suite, kind in state["results"].items() if suite not in row["unusable"]} or None

            with ThreadPoolExecutor(max_workers=count) as pool:
                list(pool.map(task, pairs))
            return [outcome(number) for number in range(len(mutants))]

        if select_all:
            count = max(1, min(jobs, sum(len(allowed[mutant[0]]) for mutant in mutants)))
            if not add_checkouts(count):
                return row

        timer = None
        if wall_deadline and deadline is not None:
            def expire():
                expired.set()
                request_stop()

            timer = threading.Timer(max(0.0, deadline - time.time()), expire)
            timer.daemon = True
            timer.start()
        try:
            if select_all:
                outcomes = spread()
                for path in paths:
                    if (listed_by[path] is not None and path not in elsewhere and allowed[path]
                            and all(suite in row["unusable"] for suite in allowed[path])):
                        unreached(path)
            else:
                with ThreadPoolExecutor(max_workers=count) as pool:
                    outcomes = list(pool.map(lambda mutant: borrow(lambda dest: score(dest, mutant)), mutants))
        finally:
            if timer is not None:
                timer.cancel()
                timer.join()  # the callback is short: after this, `expired` is final
                if expired.is_set():
                    clear_stop()
    finally:
        for dest in made_dirs:
            _drop_checkout(repo, dest)

    cut = 0
    for (path, label, _text), kinds in zip(mutants, outcomes):
        if kinds is None or kinds is CUT:
            row["not_run"] += 1
            if path in elsewhere:
                row["not_scored_at"].append((path, _line_of(label), label, elsewhere[path]))
            else:
                row["not_run_at"].append((path, _line_of(label), label))
            cut += kinds is CUT
        elif "assert" in kinds:
            row["killed"] += 1
        elif "timeout" in kinds:
            row["timeout"] += 1
        elif kinds & NOT_RED_KINDS:
            row["crashed"] += 1
        else:
            row["survived"] += 1
            row["survivors"].append((path, _line_of(label), label))
    row["made"] = len(mutants)
    if cut:
        row["notes"].append("the budget cut %d of %d mutants: not_run" % (cut, len(mutants)))
    if row["not_run"] == row["made"]:
        row["reason"] = "no mutant ran (%d not run)" % row["not_run"]
        if len(row["not_scored_at"]) == row["made"]:  # every mutant is not scored: the reason says why
            whys = sorted({why for _path, _line, _label, why in row["not_scored_at"]})
            row["reason"] += (": %s, not scored" % whys[0] if len(whys) == 1
                              else ": the suites that reach them are not scored")
        return row
    if parse_errors:
        # a rate over the files that parsed would read as the whole pull request's
        row["reason"] = "%d file(s) did not parse and were skipped (%s): no rate" % (
            len(parse_errors), ", ".join(sorted(parse_errors)))
        return row
    row["status"] = "OK"
    return row


def replay_profile(repo: str, sha: str, profile: dict, **options) -> list:
    """The rows of one pull request under `profile`: one row, or for a profile of parts the rows of the parts
    that hold something (a part that sees no product file is left out, unless every part sees none)."""
    def safely(part):
        """The row of `replay_pr`, or an UNKNOWN row when it raises, so the pull requests after this one
        still get rows. A stop (`request_stop`) is not caught."""
        try:
            return replay_pr(repo, sha, part, **options)
        except Exception as error:
            if _STOP.is_set():
                raise
            row = {"pr": 0, "sha": sha, "title": "", "status": "UNKNOWN", "made": 0, "killed": 0, "crashed": 0,
                   "timeout": 0, "survived": 0, "not_run": 0, "survivors": [], "unusable": {}, "skipped": {}, "notes": [],
                   "reason": "the replay raised %s: %s" % (type(error).__name__, error)}
            row["no_run_cause"] = row["reason"]
            try:
                row["pr"], row["title"] = _pr_of(repo, sha)
            except ValueError:
                pass
            return row

    if "parts" not in profile:
        return [safely(profile)]
    rows = []
    for name, part in profile["parts"].items():
        if part.get("pick_only"):
            if options.get("progress"):
                options["progress"]("part %s skipped: it is pick_only, so no mutant of it is made or counted" % name)
            continue
        others = [other for other_name, other in profile["parts"].items() if other_name != name]
        row = safely(dict(part, others=others))
        row["part"] = name
        rows.append(row)
    if not rows:  # every part is pick_only
        return []
    live = [row for row in rows if row["status"] != "NO_PRODUCT"]
    if live:
        return live
    rows[0].pop("part")
    return rows[:1]


def _row_line(row: dict) -> str:
    tag = " [%s]" % row["part"] if row.get("part") else ""
    head = "#%d%s %s" % (row["pr"], tag, row["status"])
    if row["status"] == "OK":
        timeout = ", timeout %d" % row["timeout"] if row.get("timeout") else ""
        not_run = ", not_run %d" % row["not_run"] if row.get("not_run") else ""
        return "%s  made %d, killed %d, crashed %d, survived %d%s%s  %s" % (
            head, row["made"], row["killed"], row["crashed"], row["survived"], timeout, not_run, row["title"])
    if row["status"] == "UNKNOWN":
        return "%s  %s  %s" % (head, row["reason"], row["title"])
    return "%s  %s" % (head, row["title"])


def format_replay_row(row: dict) -> str:
    """One pull request: its line, then each survivor, unusable suite, skipped file and note on a line of its own.
    An UNKNOWN row shows its reason and no rate."""
    lines = [_row_line(row)]
    for path, line, label in row.get("survivors", []):
        lines.append("  #%d %s:%d %s" % (row["pr"], path, line, label))
    for suite, why in sorted(row.get("unusable", {}).items()):
        lines.append("  unusable #%d %s (%s)" % (row["pr"], suite, why))
    for path, why in sorted(row.get("skipped", {}).items()):
        lines.append("  skipped #%d %s (%s)" % (row["pr"], path, why))
    for note in row.get("notes", []):
        lines.append("  note #%d %s" % (row["pr"], note))
    return "\n".join(lines)


def format_replay(rows) -> str:
    """The replay table: a header, then each row as `format_replay_row` writes it, then one totals line over
    the scored rows (counts, never a rate; none when no row is scored)."""
    lines = ["replay of %d merged pull requests" % len(rows)]
    lines.extend(format_replay_row(row) for row in rows)
    scored = [row for row in rows if row["status"] == "OK"]
    if scored:
        not_run = sum(r.get("not_run", 0) for r in scored)
        timeout = sum(r.get("timeout", 0) for r in scored)
        lines.append("scored %d: killed %d of %d mutants run (%d crashed, %d survived%s%s)" % (
            len(scored), sum(r["killed"] for r in scored), sum(r["made"] - r.get("not_run", 0) for r in scored),
            sum(r["crashed"] for r in scored), sum(r["survived"] for r in scored),
            ", %d timeout" % timeout if timeout else "", ", %d not_run" % not_run if not_run else ""))
    return "\n".join(lines)


def changed_summary(rows) -> dict:
    """The totals of the rows that `--changed` scored: made, killed, crashed, survived, not_run, and `untested`, the
    sorted unique `path:line` of each line with a mutant that survived or was not run. A line with one killed and one
    surviving mutant is untested: the share counts mutants, and the list names the lines where a wrong edit got through.
    A mutant that is not scored is counted in not_run, and its line is in `not_scored` (`path:line (why)`), not in
    `untested`. `not_read` names each skipped file, and each part with a `no_run_cause` its skipped files do not explain."""
    total = {key: sum(row.get(key, 0) for row in rows)
             for key in ("made", "killed", "crashed", "timeout", "survived", "not_run")}
    lines = {(path, line) for row in rows for path, line, _label in row.get("survivors", []) + row.get("not_run_at", [])}
    total["untested"] = ["%s:%d" % pair for pair in sorted(lines)]
    unscored = {(path, line, why) for row in rows for path, line, _label, why in row.get("not_scored_at", [])}
    total["not_scored"] = ["%s:%d (%s)" % where for where in sorted(unscored)]
    not_read = []
    for row in rows:
        not_read += ["%s (%s)" % item for item in sorted(row.get("skipped", {}).items())]
        if row.get("no_run_cause") and not row.get("cause_in_skipped"):
            what = "the %s part" % row["part"] if row.get("part") else "the change"
            not_read.append("%s (%s)" % (what, row["no_run_cause"]))
    total["not_read"] = not_read
    return total


def format_changed(rows) -> str:
    """The `--changed` report: each row as `format_replay_row` writes it, then one `catch share: K/R` line (K killed over R
    mutants that ran, a crash is no kill; a percentage only when R is above 0, so UNKNOWN never reads as a rate), then one
    `untested: path:line` line for each untested line, then one `not scored: path:line (why)` line for each not scored,
    then one `not read: what (why)` line for each changed file or part that was not read."""
    total = changed_summary(rows)
    ran = total["made"] - total["not_run"]
    lines = [format_replay_row(row) for row in rows]
    share = "%.1f%%" % (100.0 * total["killed"] / ran) if ran else ""
    lines.append("catch share: %d/%d%s" % (total["killed"], ran, " (%s)" % share if share else ""))
    lines.extend("untested: %s" % where for where in total["untested"])
    lines.extend("not scored: %s" % where for where in total["not_scored"])
    lines.extend("not read: %s" % what for what in total["not_read"])
    return "\n".join(lines)


def run_known_defects(repo: str, defects, profile: dict, deps: str, suite_timeout: float = None) -> list:
    """Replay planted defects against a clone's HEAD. Each defect is {id, name, file, old, new, argv, classify}: `old` is the one
    text in `file` that the plant replaces with `new`, and `argv` is the catcher suite, read by the classifier `classify`.
    Returns [{id, name, verdict, reason}] with the verdict CAUGHT (the suite prints an assertion on the planted copy), MISS
    (the suite passed, crashed or timed out on it) or UNKNOWN (the anchor is stale or ambiguous, the entry is malformed, the
    suite is not green on the clean copy, or the install or its link failed). Only an assertion catches, as in a replay. The run
    is in a checkout of HEAD made like a replay's, so the working tree and the repository are left as found.
    The checkout is prepared as `--changed` prepares its own. For each part of `profile` (the values of a `parts` profile, else
    the profile itself) the install runs under `deps`, a folder the caller removes, and its folder is linked beside the
    lockfile. Parts with one lockfile and one install share one install and one link; any other install runs once more. When an
    install or a link fails, every defect reads UNKNOWN and its reason names the install and the cause."""
    if not defects:
        return []
    sha = _git(repo, "rev-parse", "HEAD").strip()
    own = tempfile.mkdtemp(prefix="mutate_defects_")
    dest = os.path.join(own, "w")
    results = []

    def all_unknown(reason: str) -> list:
        return [{"id": str(d.get("id", "?")) if isinstance(d, dict) else "?",
                 "name": str(d.get("name", "")) if isinstance(d, dict) else "", "verdict": "UNKNOWN", "reason": reason}
                for d in defects]

    try:
        _make_checkout(repo, sha, dest, set(), {}, None, {})
        for part in (list(profile["parts"].values()) if "parts" in profile else [profile]):
            folder, why = _ensure_deps(repo, sha, part, deps)
            if why:
                return all_unknown("the install of the profile failed: %s" % why)
            try:
                _link_deps(dest, folder, part)
            except OSError as error:
                return all_unknown("the install could not be linked into the checkout: %s" % error)
        for defect in defects:
            results.append(_known_defect(dest, defect, suite_timeout))
    finally:
        _drop_checkout(repo, dest)
        shutil.rmtree(own, ignore_errors=True)
    return results


def _known_defect(dest: str, defect: dict, suite_timeout: float) -> dict:
    """One planted defect in checkout `dest`, which is left as it was found."""
    result = {"id": str(defect.get("id", "?")), "name": str(defect.get("name", "")), "verdict": "UNKNOWN", "reason": ""}
    try:
        file, old, new, argv = defect["file"], defect["old"], defect["new"], list(defect["argv"])
        classify = CLASSIFIERS[defect["classify"]]
    except (KeyError, TypeError) as error:
        result["reason"] = "the entry is malformed: %s %s" % (type(error).__name__, error)
        return result
    try:
        path, text = find_anchor(dest, old, [file])
    except (StaleMutant, AmbiguousMutant) as error:
        result["reason"] = str(error)
        return result
    try:
        control = run_suite_file(dest, "", suite_timeout, argv=argv, classify=classify, cwd=dest)[0]
        if control != "pass":
            result["reason"] = "the suite is not green on the clean copy (%s)" % control
            return result
        apply_mutant(dest, old, new, [file])
        try:
            kind = run_suite_file(dest, "", suite_timeout, argv=argv, classify=classify, cwd=dest)[0]
        finally:
            _write(path, text)
    except OSError as error:
        result["reason"] = "the suite did not run: %s" % error
        return result
    result["verdict"] = "CAUGHT" if kind == "assert" else "MISS"
    if kind != "assert":
        result["reason"] = {"pass": "the suite passed on the planted defect", "crash": "the suite crashed with no assertion",
                            "build": "the suite did not build: a compile or plugin error with no assertion",
                            "timeout": "the suite passed the timeout"}.get(kind, kind)
    return result


def format_known_defects(results) -> str:
    """One `CAUGHT|MISS|UNKNOWN id: name [reason]` line for each defect, then a totals line. No defect reads one line."""
    if not results:
        return "no known defects listed"
    lines = ["%s %s: %s%s" % (r["verdict"], r["id"], r["name"], " [%s]" % r["reason"] if r["reason"] else "")
             for r in results]
    counts = {verdict: sum(1 for r in results if r["verdict"] == verdict) for verdict in ("CAUGHT", "MISS", "UNKNOWN")}
    lines.append("known defects: %d caught, %d miss, %d unknown" % (counts["CAUGHT"], counts["MISS"], counts["UNKNOWN"]))
    return "\n".join(lines)
