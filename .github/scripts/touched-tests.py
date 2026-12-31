#!/usr/bin/env python3
"""Selects the test files a draft lane PR touches, for .github/workflows/lane-touched-tests.yml.

The Linux leg runs each selected test, edited or reached, that no lint job of checks.yml runs on the draft (ruling
own-draft-runs-every-reached-test), save the guard suite, merge/test_merge.py (its edited classes run) and the NEEDS_SETUP suites.
REACHED_SUITES adds the suites that no import or name selects. The Windows list holds only a test the pull request edits. The macOS
list holds each selected test that is a macOS subject, edited or reached: no other run before main is on macOS. A change to the
mutation test's mutants also gets one Linux entry that runs the mutants the change adds or alters (owner, 15:20 CST Dec 13, 2026).

Input (env): BASE_SHA, the PR's base commit. The checkout is at HEAD. When HEAD is a merge of two parents (the pull request merged with
current main), every diff starts at HEAD^1, the main tip, and BASE_SHA is not read (diff_base).
Optional (env): GREEN_HEAD, the head of the PR's newest earlier green draft run (green-head.sh), and PR_HEAD, the PR's own head. When the
change GREEN_HEAD..PR_HEAD only modifies or deletes .md files that select no test (green_head_skip), the run selects none: any=false,
an empty matrix. Any doubt keeps the whole-diff pick below.
Output: lines written to $GITHUB_OUTPUT (stdout when unset):
  files, any                    every test file or unit the Windows or macOS list holds (their union; the Linux leg's tests are in matrix and
                                commands_linux only, and a guard section entry is in matrix only), and whether it is non-empty
  files_windows, any_windows    the tests the Windows jobs run
  files_macos, any_macos        the tests the macOS jobs run, less the shared hooks suites (MACOS_SHARED, read for MACOS_WORDS), which are skipped with a reason
  matrix                        {"include": [{"os", "files"}]}, one entry per non-empty macOS shard (MACOS_SHARDS), Windows shard
                                (WINDOWS_SHARDS) and Linux shard (LINUX_SHARDS); files is a JSON list as text. A shard entry also has "name"
                                (`ubuntu-latest, shard 1 of 3`, which the run job shows as its name), and a Linux one "commands" ({path: cmd}
                                over its own files, as JSON text). The Windows and macOS shards are balanced by the seconds of SECONDS_TABLE, and a
                                class unit that the table gives `parts` runs as `unit::i/parts` items (class-shard.py), each with its key in
                                commands_windows; a file that the table gives `shard` (its own shard variable) runs as
                                `path::VAR=i/n` items (switch_split), each with its key in that leg's commands: on Windows from its
                                `windows_units` row, else its `files` row, and on Linux and macOS from its `files` row; the Linux
                                shards of a pick that holds such a file are balanced by seconds too;
                                a table that cannot be read, or a picked entry's bad row, exits 1. Edited tests/guard
                                section files add one Linux and one Windows entry (`ubuntu-latest, guard sections`), each for GUARD_SUITE
                                with "env" ({"GUARD_SECTIONS": paths joined by commas} as JSON text) that the run job exports. A diff that
                                holds MUTATE_GUARD or a .py file directly under MUTANTS_DIR adds one Linux entry, `ubuntu-latest, added
                                mutants`, for MUTATE_GUARD with "env" ({"MUTATE_SINCE": merge base} as JSON text) that the Linux run step reads
  commands_windows, commands_macos, commands_linux   {path: cmd} over that OS's files. cmd is the interpreter its checks.yml run line starts
                                with: sh, bash, node, node --test, python, python3, powershell or pwsh (mod-tests.sh files:
                                `node` for a mods test, `node --test` for a map skill test). Each OS names its own, so a
                                test run as `python` on Windows and `python3` on macOS has both.
Stdout also names every touched path and what became of it, so the run log shows each decision.

A touched path selects:
  a test file (patterns TEST_PATTERNS)                                       -> itself
  any path                                                                   -> the suites hooks/mutate_guard.py `suites_for_paths`
                                                                               picks for it, with union and without the chain that
                                                                               `--lint-suites` adds: dir/test_x.py beside it, and each tracked
                                                                               test_*.py that imports or loads its module, reads its
                                                                               name in a path expression, or matches it with a glob
                                                                               read (hooks/guard*.py, .github/workflows/checks.yml),
                                                                               by `ast`, so a name in a comment or a string selects
                                                                               nothing. A .py path also selects each test it cannot
                                                                               read or parse: unknown is not skip.
  a file the diff adds (status A), save a .md under docs/                    -> also each suite that reads .github/scripts/ci-scope.sh
                                                                               (`scope_readers`), which lists every file
  dir/x.sh                                                                   -> dir/test_x.sh, dir/x.test.sh
  dir/x.ps1                                                                  -> dir/x.test.ps1, dir/x-*.test.ps1
  any non-.md, non-test path under mods/<mod>/                               -> every *.test.mjs, *.test.js and check.mjs under
                                                                               mods/<mod>/, not node_modules (that mod's only:
                                                                               mod-tests.sh runs every mod's, each with `node`)
  dir/x.mjs, dir/x.js                                                        -> dir/x.test.{mjs,js}, dir/tests/x.test.{mjs,js}; x.mjs also dir/test_x.mjs
  any non-.md path under skills/plain-english-map/                           -> every test in its tests folder
  any non-.md, non-test path under a folder named tests                      -> every test under that folder
Each selected test then lands in one of these places, each printed with its reason, none dropped silently:
  HEAVY           the batch shards it in its own jobs. An edited one runs narrowed on Linux and Windows, as the next four
                  paragraphs say, and a PLAIN_HEAVY one that is only reached runs on Linux. macOS keeps the skip for each.
                  A touched HEAVY .py suite is read with `ast` first, and the job exits 1 when it uses a POSIX_ONLY name outside a guard
                  that excludes Windows, on a line the change adds (see posix_offences). In the draft run, a HEAVY suite that no Windows leg runs gets no other Windows read.
                  An edited merge/test_merge.py: the Linux and Windows legs list a unit `merge/test_merge.py::<Class>` for each
                  class the change reaches (reached_test_classes in hooks/mutate_guard.py) and run `merge/test_merge.py <Class>`. A leading
                  MERGE_SHARD word on the job's line is dropped, since the class names are the narrowing.
                  Edited tests/guard section files: each leg runs GUARD_SUITE under GUARD_SECTIONS, which runs the checks those files
                  register and no other. hooks/test_guard.py itself keeps the skip.
                  A PLAIN_HEAVY suite: listed whole on Linux, and on Windows when the pull request edits it.
  NEEDS_SETUP     needs a browser or a tool this workflow does not install, or runs on one OS only
  LINUX_NEEDS_SETUP, or a Linux job line that leads with `VAR=value`
                  skipped on the Linux leg only, with its reason: the leg installs no Playwright browser and no pinned tools (and node_modules only for the files its install step names), and
                  a line led by `VAR=value` would run without those variables. The full checks job runs it.
  per OS          listed for an OS when a job of checks.yml at HEAD runs on that OS and names it (see os_runs), and on
                  Windows only when the pull request edits it; on Linux not when a lint job (merge.lintJobs) runs it, and on a
                  diff wholly under docs/ only when each such lint step starts (docs_outs); skipped on each other OS, each skip
                  with its reason
An unreadable diff (no BASE_SHA on a HEAD with one parent, a base that names no commit, git fails) or a checks.yml it cannot read exits 1 and writes no output
(decision ci-unknown-is-red). A checks.yml it cannot read is a runs-on it cannot place, no jobs, a tab indent, a
flow-style step (`- {`), a one-line `steps: [...]`, a `defaults:` block that is not a hang-shell `run.shell`, or a run line that names a test after anything but
an interpreter, a leading `bin/verdict` word apart (`cd a && node t`; `FOO=x node t` too, except on a Linux job, see below) or after a chain (`&&`, `;`, `|` outside quotes: `node a.mjs && node t`).
The exit names the line. A Linux job's line may lead with `VAR=value` words before its interpreter: the leg skips that test
with a reason, and a line with no interpreter after the words still exits 1. A trailing backslash joins a line to the next. A step with `shell: powershell` or `pwsh` is read
with each backslash as a slash, and a trailing backtick joins its line to the next.
"""
import ast
import fnmatch
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile

# Test-file name patterns, matched on the file's own name.
TEST_PATTERNS = ("*.test.mjs", "*.test.js", "test_*.mjs", "test_*.py", "test_*.sh", "*.test.sh", "*.test.ps1")

# The workflow whose jobs decide each OS's list. It is read from the HEAD commit, so a lane that moves a test between
# jobs is judged by its own checks.yml.
CI_PATH = ".github/workflows/checks.yml"
# runs-on prefix -> the OS word the lists and log lines use. Any other runner is unknown, and exits 1.
OS_RUNNERS = {"windows-": "windows", "macos-": "macos", "ubuntu-": "linux"}
# The runner scripts a run text may name in place of a test path, with the tests each phase runs and the command that
# script runs each with (script -> {argument: ((glob, cmd), ...)}; "" is no argument). Read from
# .github/scripts/mod-tests.sh: phase_mods runs `node <f>` on every *.test.mjs, *.test.js and check.mjs under mods/, and
# phase_skill runs `node --test` in the map skill's tests folder. A change to that script's file lists changes this table
# and MOD_CHECK too.
MOD_CHECK = "check.mjs"
MODS_TESTS = (("mods/*.test.mjs", "node"), ("mods/*.test.js", "node"), (f"mods/*/{MOD_CHECK}", "node"))
SKILL_TESTS = (("skills/plain-english-map/tests/*.test.mjs", "node --test"),
               ("skills/plain-english-map/tests/*.test.js", "node --test"))
RUNNER_SCRIPTS = {
    ".github/scripts/mod-tests.sh": {"mods": MODS_TESTS, "skill": SKILL_TESTS, "": MODS_TESTS + SKILL_TESTS},
}

GUARD_SUITE = "hooks/test_guard.py"
# The modules of ruling 106a of decision draft-until-reviewed, whose change once ran the whole guard suite on the draft run's Linux
# leg. Those shards are dormant: GUARD_SUITE, only reached, gets no leg. A change to one still keeps the whole-diff pick (green_head_skip).
GUARD_TRIGGERS = (
    "hooks/guard_core.py",
    "hooks/guard.py",
    "hooks/override.py",
    "hooks/guard_agent_spawn.py",
    "hooks/guard_brief.py",
    "hooks/guard_throwaway.py",
    "hooks/guard_review_policy.py",
    "hooks/guard_lane_start.py",
    "hooks/guard_pages.py",
    "hooks/question_form.py",
)

# A delta since the newest earlier green draft head that holds one of these paths never skips (see green_head_skip): the selector,
# its workflow, the reader of the green head, the mutation guard and checks.yml decide what a green head proved.
GREEN_HEAD_REFUSED = (".github/scripts/touched-tests.py", ".github/workflows/lane-touched-tests.yml", ".github/scripts/green-head.sh",
                      "hooks/mutate_guard.py", CI_PATH)
FULL_SHA = re.compile(r"^(?:[0-9a-f]{40}|[0-9a-f]{64})$")

# The suite that fuzzes every guard check, so a new check reaches it without an edit to it. A guard module is a GUARD_TRIGGERS
# path or one of GUARD_MODULES.
GUARD_FUZZ_SUITE = "hooks/test_checks_never_raise.py"
GUARD_MODULES = "hooks/guard*.py"
# The modules GUARD_FUZZ_SUITE also fuzzes that are no guard module: its dispatch() reads them from the calls of hooks/guard.py.
# ReachedSuiteList in lint/test_touched_tests.py reads that dispatch and goes red on a fuzzed module no reached path names.
FUZZED_MODULES = (
    "hooks/answered_claims.py",
    "hooks/ci_wait_cap.py",
    "hooks/ci_wake.py",
    "hooks/cut_list.py",
    "hooks/file_lock.py",
    "hooks/git_reads.py",
    "hooks/lease.py",
    "hooks/local_time.py",
    "hooks/own_session.py",
    "hooks/reread_check.py",
    "hooks/send_text.py",
    "hooks/shared_names.py",
    "hooks/swlshiv_precompaction.py",
)

# The suite that checks that merge.py rebinds each name of its family files, and the files it reads as text: merge.py, the
# families and the merge tests.
SPLIT_LOADER_SUITE = "merge/test_merge_split_loader.py"
MERGE_FAMILY_FILES = ("merge/merge.py", "merge/merge_*.py", "merge/test_*.py")

# The suites that build their cases from product code, each with the product paths (a path or a glob) it is built from. A change
# that touches or deletes one lists the suite on the Linux leg, edited or not. GUARD_FUZZ_SUITE's command there also names the
# changed modules after `--modules`, unless the pull request edits the suite itself, which then runs whole.
REACHED_SUITES = (
    (GUARD_FUZZ_SUITE, GUARD_TRIGGERS + FUZZED_MODULES + (GUARD_MODULES,)),
    (SPLIT_LOADER_SUITE, MERGE_FAMILY_FILES),
)

# The mutation test of the guard, and the folder whose .py files hold more of its mutant rows. A change to either adds the
# entry of mutate_entries.
MUTATE_GUARD = "hooks/mutate_guard.py"
MUTANTS_DIR = "hooks/mutants"

# The section files of GUARD_SUITE, which runs them in its own globals.
SECTION_GLOB = "tests/guard/*"

# The suites checks.yml runs in jobs of their own (glob -> reason).
HEAVY = {
    GUARD_SUITE: "heavy: runs in the batch's shard jobs (GUARD_SHARD)",
    SECTION_GLOB: "heavy: section files of hooks/test_guard.py, which runs in the batch's shard jobs (GUARD_SHARD)",
    "merge/test_merge.py": "heavy: runs in the batch's shard jobs (MERGE_SHARD)",
    "merge/test_merge_prose_judge.py": "heavy: runs in the batch's shard jobs (MERGE_SHARD)",
    "merge/test_merge_main_run.py": "heavy: runs in the batch's shard jobs (MERGE_SHARD)",
    "merge/test_merge_audit_prs.py": "heavy: runs whole, unsharded, in the batch's checks-merge-install and checks-windows-merge-reads jobs",
    "merge/test_merge_queue.py": "heavy: runs whole, unsharded, in the batch's checks-merge-install and checks-windows-merge-state jobs",
    "merge/test_merge_ready_pass.py": "heavy: runs whole, unsharded, in the batch's checks-merge-install and checks-windows-merge-state jobs",
    "merge/test_merge_records.py": "heavy: runs whole, unsharded, in the batch's checks-merge-install and checks-windows-merge-reads jobs",
    "merge/test_merge_head_runs.py": "heavy: runs whole, unsharded, in the batch's checks-merge-install and checks-windows-merge-reads jobs",
    "janitor/test_sweep.py": "heavy: runs in the batch's checks-rest, checks-macos-sweep, checks-windows-sweep, checks-windows-sweep-2 and checks-windows-sweep-3 jobs",
    "hooks/test_install_src.sh": "heavy: runs in the batch's shell-macos and shell-macos-2 jobs as two shards, under the hang stop",
}
# The HEAVY suites that run whole on the Linux leg, and on the Windows leg when the pull request edits them. A suite whose classes take
# imported bases belongs here, not in CLASS_UNIT_SUITE: the class narrowing cannot see those classes.
PLAIN_HEAVY = ("janitor/test_sweep.py", "merge/test_merge_prose_judge.py", "merge/test_merge_audit_prs.py",
               "merge/test_merge_main_run.py", "merge/test_merge_queue.py",
               "merge/test_merge_ready_pass.py", "merge/test_merge_records.py", "merge/test_merge_head_runs.py")
# The legs that run an edited guard section file or merge class: (OS word, the runner of its matrix entries).
EDITED_LEGS = (("windows", "windows-latest"), ("linux", "ubuntu-latest"))
# A shard word a checks.yml line may lead with. A draft leg narrows a HEAVY suite by class or section file, so it runs without the word.
SHARD_ENV = re.compile(r"(?:GUARD|MERGE)_SHARD=\S*")
UNEDITED_WHY = "reached, not edited, so the draft run leaves it to the merge queue's run"

# The POSIX-only names a HEAVY suite may use only inside a guard that excludes Windows (module -> attribute names).
POSIX_ONLY = {
    "os": ("killpg", "getpgid", "setsid"),
    "signal": ("SIGHUP", "SIGKILL", "SIGQUIT", "SIGUSR1", "SIGUSR2"),
}

# Suites that need a browser or a tool this workflow does not install (glob -> reason).
NEEDS_SETUP = {
    "*/tests/page.test.mjs": "needs Playwright and Chromium; runs in checks-shoot (roadmap) or in shards in checks-waiting-page and checks-page-2 (waiting page) on Linux only",
    "skills/waiting-page/tests/test_check_designs.mjs": "needs Playwright and Chromium; runs in checks-waiting-page on Linux only",
    "lint/test_shoot.mjs": "needs Playwright and Chromium; runs in checks-shoot on Linux only",
    "lint/test_ios_ship.sh": "needs macOS tooling (bin/ios-ship); runs in shell-macos and shell-macos-2 only",
    "lint/test_sim_test.sh": "fakes every macOS tool but runs long; runs in the checks-rest job (shell_macos flag) on a pull request, and in shell-macos and shell-macos-2",
}

# Suites a Linux job of checks.yml runs after setup the draft Linux leg does not do (glob -> reason). The leg skips them on Linux only.
LINUX_NEEDS_SETUP = {
    "actions/code-check/test_action.py": "needs the pinned tools its checks job installs (pipx pins, npm ci of the code-check tools), which the draft Linux leg does not",
    "lint/test_zero_case_runs.py": "needs tsc on PATH, which its checks job sets up and the draft Linux leg does not",
    "lint/test_check_comment_narration.py": "needs tsc on PATH, which its checks job sets up and the draft Linux leg does not",
    "lint/test_retired_names.py": "needs the full git history (its real-id cases read an old store commit, as lint/check_retired_names.py's exemption does); its checks job checks out fetch-depth 0 and the draft Linux leg fetch-depth 50",
}
# The reason for a Linux job line that leads with `VAR=value` words (the leg would run the interpreter without them).
LINUX_ENV_PREFIX_WHY = "needs the setup its Linux job gives the line ({words}), which the draft Linux leg does not"

# R61 part 4: the macOS leg of a lane runs a test only when its subject is macOS. A shared suite (one that runs the same on every
# OS) proves nothing more on a lane push, and the batch's macOS run covers it. A hooks test is shared by default (MACOS_SHARED,
# glob -> reason), unless its own text names a macOS thing (MACOS_WORDS: the file is read) or MACOS_SUBJECT names it. An
# unreadable file and a test no list covers stay on the macOS leg: unknown is not skip. ci-scope.sh's checks_macos flag is too
# wide to define this (any hooks/ edit sets it), so these lists are the one home. A product file selects its test through
# candidates(), so a change to janitor/install_launchd.py reaches janitor/test_install_launchd.py.
MACOS_SHARED = {
    "hooks/test_*.py": "a hook suite with no macOS word in its text runs the same on every OS",
}
# The words that make a test a macOS subject: darwin (also a faked Darwin uname), macos, launchd and xcrun.
MACOS_WORDS = re.compile(r"darwin|macos|launchd|xcrun", re.IGNORECASE)
# A test that runs code with a darwin arm or macOS-only tooling. It stays on the macOS leg even inside a shared glob.
MACOS_SUBJECT = {
    "janitor/test_install_launchd.py": "tests the launchd installer",
    "janitor/test_session_end_sweep.py": "tests the session-end sweep, whose process-start read has a darwin arm",
    "hooks/test_guard_load_os.py": "checks the guard's load reader against the macOS tools (its darwin arm)",
    "lint/test_rm_shim.py": "tests the rm shim over the real macOS rm (its darwin arm)",
    "lint/test_gh_shim.py": "tests the gh shim over the real macOS openssl and git, beside the rm shim's suite",
    "hooks/test_sim_boot_record.py": "tests the iOS simulator boot record, which reads macOS launchd state",
}


def shared_on_macos(test):
    """The reason `test` is a shared suite that the macOS leg skips, or None when it stays. It stays when MACOS_SUBJECT names
    it, when its own text has a MACOS_WORDS word, and when the file cannot be read (unknown is not skip)."""
    why = reason(test, MACOS_SHARED)
    if not why or reason(test, MACOS_SUBJECT):
        return None
    try:
        with open(test, encoding="utf-8", errors="replace") as f:
            return None if MACOS_WORDS.search(f.read()) else why
    except OSError:
        return None

MAP_DIR = "skills/plain-english-map/"
MAP_TESTS = MAP_DIR + "tests/"
# Suites that load a package of the root `npm ci` (glob -> reason). The draft Linux leg installs it for these paths
# (lane-touched-tests.yml). The pending red run step runs a test in a copy with no node_modules, so its red would prove nothing.
ROOT_NPM_SUITES = {MAP_DIR + "*": "needs the root `npm ci` (typescript), which the draft Linux leg runs for it and the pending red run step does not"}


def fail(message):
    print(f"touched-tests: {message}", file=sys.stderr)
    sys.exit(1)


def git(*args):
    r = subprocess.run(["git", *args], capture_output=True)
    if r.returncode:
        fail(f"git {args[0]} failed: {r.stderr.decode(errors='replace').strip()}")
    return r.stdout.decode(errors="replace")


def is_test(path):
    name = path.rsplit("/", 1)[-1]
    return any(fnmatch.fnmatchcase(name, pattern) for pattern in TEST_PATTERNS)


def reason(path, table):
    for glob, why in table.items():
        if fnmatch.fnmatchcase(path, glob):
            return why
    return None


def _dotted(node):
    """The dotted name an Attribute or Name chain spells ("os.name"), or None."""
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if not isinstance(node, ast.Name):
        return None
    return ".".join([node.id, *reversed(parts)])


def _constants(node):
    """The values of a constant, or of a tuple, list or set of constants. None when any element is not a constant."""
    items = node.elts if isinstance(node, (ast.Tuple, ast.List, ast.Set)) else [node]
    if all(isinstance(i, ast.Constant) for i in items):
        return [i.value for i in items]
    return None


def on_windows(test, env=None):
    """What the condition `test` evaluates to on Windows (os.name "nt", sys.platform "win32"): True, False, or None when it is
    not a plain os.name or sys.platform test. Three-valued, so `and`, `or` and `not` carry the unknown through. An `if` body
    runs only when its condition is true, so the body is safe on Windows when this is False, and the else arm when it is
    True. skipIf skips when true, so it excuses a suite when this is True; skipUnless, when False. Evaluating on Windows,
    never matching a spelling, is what makes the direction count: skipIf(os.name == "posix") is False here.
    `env` is {name: expression} for the flags in scope (scope_env): a name in it is read as its expression."""
    env = env or {}
    if isinstance(test, ast.Name):
        if test.id not in env:
            return None
        return on_windows(env[test.id], {k: v for k, v in env.items() if k != test.id})
    if isinstance(test, ast.UnaryOp) and isinstance(test.op, ast.Not):
        inner = on_windows(test.operand, env)
        return None if inner is None else not inner
    if isinstance(test, ast.BoolOp):
        seen = [on_windows(v, env) for v in test.values]
        decisive = isinstance(test.op, ast.Or)
        if decisive in seen:
            return decisive
        return None if None in seen else not decisive
    if isinstance(test, ast.Compare) and len(test.ops) == 1 and len(test.comparators) == 1:
        windows = {"os.name": "nt", "sys.platform": "win32"}.get(_dotted(test.left))
        values = _constants(test.comparators[0])
        if windows is None or values is None:
            return None
        if isinstance(test.ops[0], (ast.Eq, ast.In)):
            return windows in values
        if isinstance(test.ops[0], (ast.NotEq, ast.NotIn)):
            return windows not in values
        return None
    if (isinstance(test, ast.Call) and isinstance(test.func, ast.Attribute) and test.func.attr == "startswith"
            and _dotted(test.func.value) == "sys.platform" and len(test.args) == 1 and not test.keywords):
        prefixes = _constants(test.args[0])
        if prefixes is None or not all(isinstance(p, str) for p in prefixes):
            return None
        return any("win32".startswith(p) for p in prefixes)
    return None


def skip_decorator_excuses(decorator, env=None):
    """True when `decorator` is unittest's skipIf or skipUnless with a condition that skips the test on Windows."""
    if not isinstance(decorator, ast.Call) or not decorator.args:
        return False
    name = (_dotted(decorator.func) or "").rsplit(".", 1)[-1]
    if name not in ("skipIf", "skipUnless"):
        return False
    return on_windows(decorator.args[0], env) is (name == "skipIf")


def scope_env(outer, body, params=(), poisoned=frozenset()):
    """The flags in scope inside a module or def body: `outer`, less each name this scope binds, plus each name this scope
    binds once, by a plain `name = <expression>` (or an annotated one), as {name: expression}. A name bound twice, by a loop,
    an import, a def or a global in any def (`poisoned`) is no flag. Bodies of nested defs, classes and lambdas are their own
    scopes. on_windows() reads a flag's expression, so only an os.name or sys.platform test gives a value."""
    counts, bound = {}, {}

    def bind(name, n=1):
        counts[name] = counts.get(name, 0) + n

    def visit(node):
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                bind(child.name)
                continue
            if isinstance(child, ast.Lambda):
                continue
            if isinstance(child, ast.Name) and isinstance(child.ctx, (ast.Store, ast.Del)):
                bind(child.id)
            elif isinstance(child, (ast.Import, ast.ImportFrom)):
                for alias in child.names:
                    bind((alias.asname or alias.name).split(".")[0])
            elif isinstance(child, (ast.Global, ast.Nonlocal)):
                for name in child.names:
                    bind(name, 2)
            elif isinstance(child, ast.Assign) and len(child.targets) == 1 and isinstance(child.targets[0], ast.Name):
                bound[child.targets[0].id] = child.value
            elif isinstance(child, ast.AnnAssign) and child.value is not None and isinstance(child.target, ast.Name):
                bound[child.target.id] = child.value
            visit(child)

    for stmt in body:
        visit(ast.Module(body=[stmt], type_ignores=[]))
    for name in params:
        bind(name, 2)
    env = {k: v for k, v in outer.items() if k not in counts}
    env.update({k: v for k, v in bound.items() if counts.get(k) == 1 and k not in poisoned})
    return env


def exits(stmts):
    """True when the statement list `stmts` always ends the enclosing function, module, test or loop pass on reaching it: a
    return, raise, continue or break, a call to skipTest (any receiver), sys.exit, exit or quit, or an `if` whose two arms both exit."""
    for stmt in stmts:
        if isinstance(stmt, (ast.Return, ast.Raise, ast.Continue, ast.Break)):
            return True
        if isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Call):
            func = stmt.value.func
            if (isinstance(func, ast.Attribute) and func.attr == "skipTest") or _dotted(func) in ("sys.exit", "exit", "quit"):
                return True
        if isinstance(stmt, ast.If) and exits(stmt.body) and exits(stmt.orelse):
            return True
    return False


def posix_offences(path, source, added=None):
    """One `path:line: message` string for each POSIX_ONLY name that `source` uses outside a guard that excludes Windows, and
    one for a source that cannot be parsed (unknown is red, not skip). A guard is a def or class under skipIf or skipUnless
    that skips Windows, an `if` body whose condition is false on Windows, or the else arm of an `if` whose condition is true
    on Windows, or each statement after an `if` whose Windows arm always exits (see exits). A skip decorator covers the function bodies
    under it, not a class body or a def's default arguments, which run at import. Any other guard covers everything nested in it. A name bound once to an os.name or sys.platform test is read as that test (scope_env). The source is read with `ast`, so a name in a comment or a string
    counts for nothing. A name is `os.killpg`, `from os import killpg` (the import line is the offence: on Windows the import
    itself raises) or `s.SIGHUP` under `import signal as s`. With `added` (a set of line numbers), only a name on such a line
    counts: a call already on the base is an existing offence, and this change does not own it."""
    try:
        tree = ast.parse(source, filename=path)
    except (SyntaxError, ValueError, RecursionError) as e:
        return [f"{path}:{getattr(e, 'lineno', None) or 1}: cannot parse this heavy suite, so its POSIX-only calls are unread ({e})"]
    found = []
    modules = {m: m for m in POSIX_ONLY}
    poisoned = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.update({a.asname: a.name for a in node.names if a.asname and a.name in POSIX_ONLY})
        elif isinstance(node, (ast.Global, ast.Nonlocal)):
            poisoned.update(node.names)

    def hit(line, name):
        if added is None or line in added:
            found.append(f"{path}:{line}: {name} is POSIX-only and has no guard that excludes Windows (skipIf on os.name == 'nt', "
                         "skipUnless on os.name != 'nt', an if on os.name or sys.platform, or an earlier `if` on Windows that "
                         "returns, raises, continues, calls skipTest or sys.exit)")

    def block(stmts, guarded, env, skipped=False):
        """Walk a statement list in order. An `if` whose Windows arm always exits guards each statement after it in this list."""
        for stmt in stmts:
            walk(stmt, guarded, env, skipped)
            if not guarded and isinstance(stmt, ast.If):
                verdict = on_windows(stmt.test, env)
                arm = stmt.body if verdict is True else stmt.orelse if verdict is False else None
                guarded = bool(arm) and exits(arm)

    def walk(node, guarded, env, skipped=False):
        """`skipped` is a skip decorator on an enclosing class or def. It guards only a function body, which runs with the test:
        a class body and a def's default arguments run when the module loads, on Windows too."""
        is_def = isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        if is_def or isinstance(node, ast.ClassDef):
            skipped = skipped or any(skip_decorator_excuses(d, env) for d in node.decorator_list)
            if isinstance(node, ast.ClassDef):
                # A class body binds names that its methods do not read, so keep only the flags it leaves alone.
                inner = scope_env(env, node.body, poisoned=poisoned)
                env = {k: v for k, v in env.items() if inner.get(k) is v}
            else:
                args = node.args
                names = [a.arg for a in args.posonlyargs + args.args + args.kwonlyargs] + [a.arg for a in (args.vararg, args.kwarg) if a]
                env = scope_env(env, node.body, names, poisoned)
        if isinstance(node, ast.If):
            verdict = on_windows(node.test, env)
            walk(node.test, guarded, env, skipped)
            block(node.body, guarded or verdict is False, env, skipped)
            block(node.orelse, guarded or verdict is True, env, skipped)
            return
        if not guarded and isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
            module = modules.get(node.value.id)
            if module and node.attr in POSIX_ONLY[module]:
                hit(node.lineno, f"{module}.{node.attr}")
        if not guarded and isinstance(node, ast.ImportFrom) and node.level == 0:
            for alias in node.names:
                if alias.name in POSIX_ONLY.get(node.module, ()):
                    hit(node.lineno, f"{node.module}.{alias.name}")
        for field, value in ast.iter_fields(node):
            covered = guarded or (is_def and field == "body" and skipped)
            if isinstance(value, list) and value and all(isinstance(v, ast.stmt) for v in value):
                block(value, covered, env, skipped)
            elif isinstance(value, list):
                for child in value:
                    if isinstance(child, ast.AST):
                        walk(child, covered, env, skipped)
            elif isinstance(value, ast.AST):
                walk(value, covered, env, skipped)

    try:
        block(tree.body, False, scope_env({}, tree.body, poisoned=poisoned))
    except RecursionError as e:
        return [f"{path}:1: cannot read this heavy suite, so its POSIX-only calls are unread ({e})"]
    return found


def added_lines(base, path):
    """The set of line numbers the change from `base` to HEAD adds or rewrites in `path`, from the zero-context diff hunks."""
    added = set()
    for start, count in re.findall(r"^@@ -\S+ \+(\d+)(?:,(\d+))? @@", git("diff", "-U0", "--no-renames", f"{base}...HEAD", "--", path),
                                   re.MULTILINE):
        added.update(range(int(start), int(start) + (1 if count == "" else int(count))))
    return added


def deleted_points(base, path):
    """The set of line numbers in the new `path` after which the change from `base` to HEAD only deletes lines (a `+c,0` hunk). In a
    zero-context diff `c` is the line before the deletion, and 0 means the top of the file, which maps to line 1."""
    points = set()
    for start in re.findall(r"^@@ -\S+ \+(\d+),0 @@", git("diff", "-U0", "--no-renames", f"{base}...HEAD", "--", path), re.MULTILINE):
        points.add(max(int(start), 1))
    return points


def deleted_old_lines(base, path):
    """The set of line numbers in the OLD `path` (at the merge base of `base` and HEAD) that the change deletes or rewrites, from the
    `-a,b` side of each zero-context hunk. Where a deletion lands in the new file depends on how git aligns the hunk, so the old side
    is the exact record of what was removed."""
    lines = set()
    for start, count in re.findall(r"^@@ -(\d+)(?:,(\d+))? \+\S+ @@", git("diff", "-U0", "--no-renames", f"{base}...HEAD", "--", path),
                                   re.MULTILINE):
        lines.update(range(int(start), int(start) + (1 if count == "" else int(count))))
    return lines


def old_side_classes(reach, base, path, source):
    """The test classes the lines the change deletes reach, read on the old file at the merge base: the names `reach` gives for the
    old text that still exist as classes in the new `source`, as the new-side closure of those names (their new spans passed as
    changed lines), so a subclass added or kept in the new file is reached too. The old names are not listed themselves: only
    `reach` on the new file lists a class, so a class that lost its last test method has no unit. An old file that cannot be read or parsed (a new
    file, say) gives no classes: the caller's `deleted_points` mapping is the fallback."""
    r = subprocess.run(["git", "merge-base", base, "HEAD"], capture_output=True)
    if r.returncode:
        return set()
    old = subprocess.run(["git", "show", f"{r.stdout.decode().strip()}:{path}"], capture_output=True)
    if old.returncode:
        return set()
    try:
        gone = deleted_old_lines(base, path)
        kept_names = reach(old.stdout.decode("utf-8"), gone)
        tree = ast.parse(source)
    except (ValueError, SyntaxError):
        return set()
    spans = set()
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and node.name in kept_names:
            first = min([node.lineno] + [d.lineno for d in node.decorator_list])
            spans.update(range(first, (node.end_lineno or node.lineno) + 1))
    return reach(source, spans)


# The one HEAVY suite whose touched classes the Linux and Windows legs run, one unit `<path>::<Class>` each (reached_test_classes in
# the home). macOS keeps its HEAVY skip.
CLASS_UNIT_SUITE = "merge/test_merge.py"
UNIT_SEP = "::"


def reached_units(test, base):
    """(units, offences) for the touched suite `test`: `test::Class` for each class that the lines the change from `base` adds reach.
    A file that cannot be read or parsed, or a home with no `reached_test_classes`, gives no units and one offence line: an unread
    diff is red (the caller exits 1 on any offence), never an empty list."""
    reach = getattr(home(), "reached_test_classes", None)
    if reach is None:
        return [], [f"{test}:1: hooks/mutate_guard.py has no reached_test_classes, so the classes the change reaches are unknown"]
    try:
        with open(test, "rb") as f:
            source = f.read().decode("utf-8")
        classes = reach(source, added_lines(base, test) | deleted_points(base, test)) | old_side_classes(reach, base, test, source)
    except (OSError, ValueError, SyntaxError) as e:
        return [], [f"{test}:1: cannot read which classes the change reaches ({e})"]
    return [f"{test}{UNIT_SEP}{name}" for name in sorted(classes)], []


def heavy_offences(test, base):
    """posix_offences() of the touched HEAVY .py suite `test`, read from the checkout, for the lines the change from `base` adds.
    An unreadable file is an offence."""
    try:
        with open(test, "rb") as f:
            return posix_offences(test, f.read(), added_lines(base, test))
    except OSError as e:
        return [f"{test}:1: cannot read this heavy suite, so its POSIX-only calls are unread ({e})"]


# The selection of suites that read or load a path has one home, hooks/mutate_guard.py: `suites_for_paths` (the scan `--lint-suites`
# runs for `bin/ci-job --lint`: imports, loader calls, path reads, glob reads and calls through an import)
# and `scope_readers` (the suites that read the scope script, picked for each added file). It is stdlib-only, so this script
# loads it by path from the checkout it sits in. This script adds no matcher of its own for them. It passes no `chain`: the chain a loaded
# module imports selects 144 suites for a guard_core.py change, against 18 without it.
_HOME = None


def home():
    """The hooks/mutate_guard.py module, loaded once by path."""
    global _HOME
    if _HOME is None:
        hooks = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "hooks")
        sys.path.insert(0, hooks)
        spec = importlib.util.spec_from_file_location("mutate_guard_home", os.path.join(hooks, "mutate_guard.py"))
        _HOME = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_HOME)
    return _HOME


def load_profile(source):
    """`_load_profile` of hooks/mutate_guard.py for `source`: (import stems, loader basenames, read basenames)."""
    return home()._load_profile(source)


class in_root:
    """Run the home's selectors with `root` as the working folder: they open each tracked path from there. A root of "." changes nothing."""

    def __init__(self, root):
        self.root = root
        self.before = None

    def __enter__(self):
        if os.path.abspath(self.root) != os.getcwd():
            self.before = os.getcwd()
            os.chdir(self.root)

    def __exit__(self, *exc):
        if self.before is not None:
            os.chdir(self.before)


# {(root, test): (stat key, parses)}, kept while the file's size and mtime hold.
_PARSES = {}


def unreadable_tests(tracked, root):
    """The tracked Python tests that cannot be read or parsed. The home reads such a test as one with no import and no read, so it
    lists none of them: unknown is not skip, so a change to a Python file lists each one."""
    found = set()
    for t in tracked:
        if not (t.endswith(".py") and is_test(t)):
            continue
        full = os.path.join(root, *t.split("/"))
        try:
            info = os.stat(full)
            key = (info.st_size, info.st_mtime_ns)
            cached = _PARSES.get((root, t))
            if cached and cached[0] == key:
                parses = cached[1]
            else:
                with open(full, "rb") as f:
                    ast.parse(f.read(), filename=t)
                parses = True
        except (OSError, SyntaxError, ValueError):
            parses = False
        else:
            _PARSES[(root, t)] = (key, parses)
        if not parses:
            found.add(t)
    return found


def added_candidates(tracked, root=".", cache=None):
    """The suites a diff that adds a file selects: each one that reads the scope script, which lists every file (`scope_readers`)."""
    with in_root(root):
        return home().scope_readers(tracked, os.curdir, {} if cache is None else cache)


def candidates(path, tracked, root=".", cache=None):
    """The test files `path` selects, from the tracked paths at HEAD. `root` is the checkout the tracked paths sit in: the selector
    reads each test there, not in the current folder. `cache` (optional) is the home's profile cache, shared across paths."""
    # A file that a HEAVY glob names is selected even when its name is no test name (a section file), so the log skips it with its reason.
    if is_test(path) or reason(path, HEAVY):
        return {path}
    found = set()
    directory, _, name = path.rpartition("/")
    prefix = directory + "/" if directory else ""
    stem, dot, ext = name.rpartition(".")
    with in_root(root):
        found |= home().suites_for_paths([path], tracked, union=True, cache={} if cache is None else cache)
    if dot and ext == "py":
        found |= unreadable_tests(tracked, root)
    elif dot and ext == "sh":
        found.add(f"{prefix}test_{stem}.sh")
        found.add(f"{prefix}{stem}.test.sh")
    elif dot and ext == "ps1":
        found.add(f"{prefix}{stem}.test.ps1")
        found |= {t for t in tracked if t.rpartition("/")[0] == directory
                  and fnmatch.fnmatchcase(t.rpartition("/")[2], f"{stem}-*.test.ps1")}
    elif dot and ext in ("mjs", "js"):
        for test_ext in ("mjs", "js"):
            found.add(f"{prefix}{stem}.test.{test_ext}")
            found.add(f"{prefix}tests/{stem}.test.{test_ext}")
        if ext == "mjs":
            found.add(f"{prefix}test_{stem}.mjs")
    if not path.endswith(".md"):
        if path.startswith(MAP_DIR):
            found |= {t for t in tracked if t.startswith(MAP_TESTS) and is_test(t)}
        parts = path.split("/")
        if parts[0] == "mods" and len(parts) > 2 and "node_modules" not in parts:
            mod = "/".join(parts[:2]) + "/"
            found |= {t for t in tracked if t.startswith(mod) and "node_modules" not in t.split("/")
                      and (t.endswith((".test.mjs", ".test.js")) or t.rpartition("/")[2] == MOD_CHECK)}
        if "tests" in parts[:-1]:
            folder = "/".join(parts[: parts.index("tests") + 1]) + "/"
            found |= {t for t in tracked if t.startswith(folder) and is_test(t)}
    return {c for c in found if c in tracked}


# A YAML mapping key line: indent, an optional "- " list dash, the key, and the rest of the line.
KEY_LINE = re.compile(r"^(?P<indent> *)(?P<dash>- +)?(?P<key>[A-Za-z0-9_.-]+):(?:[ \t]+(?P<value>.*?))?[ \t]*$")


def one_line_scalar(value):
    """A one-line YAML scalar's text, with its comment cut and its quotes removed; None when it is not one."""
    value = (value or "").strip()
    if value[:1] in ("'", '"'):
        end = value.find(value[0], 1)
        if end < 0:
            return None
        tail = value[end + 1:]
        # Only whitespace, or a comment that follows whitespace, may come after the closing quote.
        return value[1:end] if not tail.strip() or (tail[0] in " \t" and tail.strip().startswith("#")) else None
    value = re.split(r"[ \t]#", value, maxsplit=1)[0].strip()
    return value if value and value[0] not in "#[{|>&*!" and "${{" not in value else None


def steps_home():
    """lint/workflow_steps.py, the one reader of a `shell:` line that wraps its shell in bin/hang-shell, loaded from the checkout this script sits in."""
    lint = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "lint")
    if lint not in sys.path:
        sys.path.append(lint)
    import workflow_steps
    return workflow_steps


def shell_name(value):
    """The shell a step's `shell:` value names, a hang-shell line read as the shell it wraps."""
    return steps_home().shell_name(value)


def defaults_run_the_hang_shell(lines, start):
    """True when the `defaults:` block (a workflow's, or a job's) whose key is the line before index `start` holds only `run.shell`, a hang-shell line with no
    shell name: a step that names no shell then runs the runner's own default shell, as it does without the block. Any other default would change how a step reads."""
    own = len(lines[start - 1]) - len(lines[start - 1].lstrip(" "))
    body = []
    for line in lines[start:]:
        if line.strip() and not line.lstrip().startswith("#"):
            if len(line) - len(line.lstrip(" ")) <= own:
                break
            body.append(line)
    if len(body) != 2 or body[0].strip() != "run:" or not body[1].strip().startswith("shell:"):
        return False
    return steps_home().is_hang_shell_default(one_line_scalar(body[1].strip()[len("shell:"):]))


def ci_jobs(text):
    """{job: (runs-on, [(line, run text, line join)])} for each job under the top-level `jobs:` of a workflow. A hand
    parser: the runner image has no YAML module. `line join` is the step shell's line continuation. A run text is the line's
    value plus every deeper line after it, so a block scalar (`run: |`), a folded one and a plain continuation are each
    read whole. `line` is the number of the `run:` key's line, so the nth line of its text is line + n - 1. A job this cannot read exits 1: a job read as no job would drop its
    tests in silence."""
    jobs, job, job_indent, prop_indent, in_jobs = {}, None, None, None, False
    in_steps, step_indent, step_col, step_no = False, None, None, 0
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        i += 1
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        indent = len(line) - len(line.lstrip(" "))
        if line[indent] == "\t":
            fail(f"{CI_PATH} line {i} is indented with a tab")
        m = KEY_LINE.match(line)
        if indent == 0:
            if m and m["key"] == "defaults" and not defaults_run_the_hang_shell(lines, i):
                fail(f"{CI_PATH} line {i} sets workflow-level defaults, which this cannot read: a default shell would change how a step reads")
            in_jobs = bool(m) and m["key"] == "jobs" and not m["dash"] and one_line_scalar(m["value"]) is None
            job = None
            continue
        if not in_jobs:
            continue
        if job_indent is None:
            job_indent = indent
        if indent < job_indent:
            fail(f"{CI_PATH} line {i} sits between the top level and the jobs: {line.strip()!r}")
        if indent == job_indent:
            if not m or m["dash"] or m["value"]:
                fail(f"{CI_PATH} line {i} is not a job name: {line.strip()!r}")
            job, prop_indent = m["key"], None
            if job in jobs:
                fail(f"{CI_PATH} names job {job} twice")
            jobs[job] = [None, [], {}]
            in_steps, step_indent, step_col, step_no = False, None, None, 0
            continue
        if prop_indent is None:
            prop_indent = indent
        if indent == prop_indent and m and not m["dash"]:
            in_steps = m["key"] == "steps"
            step_indent, step_col, step_no = None, None, 0
            if m["key"] == "defaults" and not defaults_run_the_hang_shell(lines, i):
                fail(f"{CI_PATH} line {i} sets job {job}'s defaults, which this cannot read: a default shell would change how a step reads")
            if in_steps and m["value"] and not m["value"].startswith("#"):
                fail(f"{CI_PATH} line {i} writes job {job}'s steps on one line, which this cannot read: {line.strip()!r}")
        if in_steps and re.match(r"-[ \t]+\{", line.lstrip(" ")) and step_indent in (None, indent):
            fail(f"{CI_PATH} line {i} is a flow-style step, which this cannot read; the job {job} would be misread: "
                 f"{line.strip()!r}")
        if not m:
            continue
        key_col = indent + len(m["dash"] or "")
        if in_steps and m["dash"] and step_indent in (None, indent):
            step_indent, step_col, step_no = indent, key_col, step_no + 1
        if m["key"] == "runs-on" and indent == prop_indent and not m["dash"]:
            runner = one_line_scalar(m["value"])
            if runner is None or jobs[job][0] is not None:
                fail(f"{CI_PATH} job {job}: cannot read runs-on {m['value']!r}; the OS lists would be unknown")
            jobs[job][0] = runner
        elif m["key"] == "shell" and in_steps and key_col == step_col:
            jobs[job][2][step_no] = shell_name(one_line_scalar(m["value"]))
        elif m["key"] == "run":
            start, body = i, [m["value"] or ""]
            while i < len(lines) and (not lines[i].strip() or len(lines[i]) - len(lines[i].lstrip(" ")) > key_col):
                body.append(lines[i])
                i += 1
            jobs[job][1].append((step_no if in_steps else 0, start, "\n".join(body)))
    if not jobs:
        fail(f"{CI_PATH} has no jobs this can read")
    for name, (runner, _, _) in jobs.items():
        if runner is None:
            fail(f"{CI_PATH} job {name} has no runs-on this can read; the OS lists would be unknown")
    # A powershell step names a path with a backslash (lint\\test_x.py). Read it as the slash form the lists use. Its
    # line continuation is a trailing backtick; a bash step's is a trailing backslash.
    out = {}
    for name, (runner, runs, shells) in jobs.items():
        out[name] = (runner, [])
        for step, start, text in runs:
            if shells.get(step) in POWERSHELLS:
                out[name][1].append((start, text.replace("\\", "/"), "`"))
            else:
                out[name][1].append((start, text, "\\"))
    return out


POWERSHELLS = ("powershell", "pwsh")


def os_of(job, runner):
    for prefix, word in OS_RUNNERS.items():
        if runner.startswith(prefix):
            return word
    fail(f"{CI_PATH} job {job} runs on {runner!r}, a runner this cannot place on an OS")


def name_match(text, path):
    """The match of `path` named as a whole path in `text`, not as part of a longer one; None when it is not named."""
    return re.search(rf"(?<![\w./\\-])(?:\./)?{re.escape(path)}(?![\w./\\-])", text)


# The interpreters a run line may start with. The command a test runs with is this word (`node --test` for node's runner).
INTERPRETERS = ("sh", "bash", "node", "python", "python3", "powershell", "pwsh")
# The directories an interpreter may be named from by absolute path (`/bin/bash`). Only these exact forms read as the
# bare interpreter; any other absolute path (`/tmp/bash`) may be a different program, so it is not read.
INTERPRETER_DIRS = ("/bin", "/usr/bin", "/usr/local/bin")


def interpreter_word(word):
    """The bare interpreter `word` names, as `bash` or as `<dir>/bash` with a dir of INTERPRETER_DIRS; None otherwise."""
    directory, _, name = word.rpartition("/")
    if name in INTERPRETERS and (not directory and "/" not in word or directory in INTERPRETER_DIRS):
        return name
    return None


def chain_before(prefix):
    """The first chain operator (`&&`, `;`, `|`) in `prefix` outside quotes, or None. `||` reads as `|`."""
    quote = None
    for k, ch in enumerate(prefix):
        if quote:
            quote = None if ch == quote else quote
        elif ch in "'\"":
            quote = ch
        elif ch in ";|" or prefix.startswith("&&", k):
            return prefix[k:k + 2] if ch == "&" else ch
    return None


ENV_ASSIGNMENT = re.compile(r"[A-Za-z_]\w*=\S*")


def line_command(start, text, match, join, env_ok=False):
    """The command the run line that names the path `match` found starts with: a word of INTERPRETERS, or `node --test`
    for node's test runner. `start` is the line number of text's first line. The line is the logical line, so a
    trailing `join` (a backslash, or a backtick in a powershell step) joins the next line. Anything else before the
    interpreter, a leading `bin/verdict` word apart (an env prefix, `cd a &&`, `if`, the path itself), or a chain between the interpreter and the path,
    exits 1 naming the line: the run could not be reproduced from its command word alone.
    Returns (command, env words). `env_ok` (a Linux job's lines, whose shell reads `VAR=value command`): leading `VAR=value`
    words are read past and returned, and the command is the interpreter after them. A line with no interpreter after them
    still exits 1. The leg would run the interpreter without those variables, so a caller skips a test whose words are not empty."""
    rows = text.split("\n")
    index = text.count("\n", 0, match.start())
    first = index
    while first > 0 and rows[first - 1].rstrip().endswith(join):
        first -= 1
    column = match.start() - (text.rfind("\n", 0, match.start()) + 1)
    joined = [row.rstrip().removesuffix(join) for row in rows[first:index]]
    words = " ".join(joined + [rows[index]]).split()
    chain = chain_before(" ".join(joined + [rows[index][:column]]))
    if chain:
        fail(f"{CI_PATH} line {start + first} names a test after a chain ({chain!r}), so its command cannot be read from "
             f"the line's first word: {' '.join(words)!r}")
    env = []
    if env_ok:
        while words and ENV_ASSIGNMENT.fullmatch(words[0]):
            env.append(words.pop(0))
    if words[:1] == ["bin/verdict"]:  # the hang-stop wrapper; every leg runs its files through bin/verdict itself, so the command is what follows
        words = words[1:]
    interpreter = interpreter_word(words[0]) if words else None
    if interpreter is None:
        fail(f"{CI_PATH} line {start + first} names a test after {words[0] if words else 'nothing'!r}, not an interpreter "
             f"({', '.join(INTERPRETERS)}), so its command cannot be read: {' '.join(words)!r}")
    return ("node --test" if interpreter == "node" and words[1:2] == ["--test"] else interpreter), env


def script_globs(text):
    """The (test glob, command) pairs of each runner script (RUNNER_SCRIPTS) that `text` names, by the phase argument
    it passes."""
    globs = []
    for script, phases in RUNNER_SCRIPTS.items():
        for m in re.finditer(rf"(?<![\w./\\-])(?:\./)?{re.escape(script)}(?![\w./\\-])(?:[ \t]+(\w+))?", text):
            arg = m[1] or ""
            if arg not in phases:
                fail(f"{CI_PATH} runs {script} with argument {arg!r}, which names no phase this knows")
            globs.extend(phases[arg])
    return globs


def os_runs():
    """{OS word: [(line, run text, line join)]} for the Windows, macOS and Linux jobs of checks.yml at HEAD."""
    texts = {word: [] for word in OS_RUNNERS.values()}
    for job, (runner, runs) in ci_jobs(git("show", f"HEAD:{CI_PATH}")).items():
        texts[os_of(job, runner)].extend(runs)
    return texts


def command_for(test, runs, env_ok=False):
    """(command, env words) a run text of `runs` runs `test` with: the interpreter its run line starts with, or the command of
    the runner script whose globs cover it. (None, []) when no run text names it. `runs` is [(line, run text, line join)]."""
    for start, text, join in runs:
        found = name_match(text, test)
        if found:
            return line_command(start, text, found, join, env_ok)
        for glob, cmd in script_globs(text):
            if fnmatch.fnmatchcase(test, glob):
                return cmd, []
    return None, []


# The word a log line uses for each OS word.
LABELS = {"windows": "Windows", "macos": "macOS", "linux": "Linux"}

# The draft run's Linux pick runs in up to this many shards, one job each, balanced by the seconds of SECONDS_TABLE. A shard with no
# suite starts no job, and no job has a time cap (decision hang-stop), so the count is a speed choice. Raise it when one shard is the
# slowest job of the run.
LINUX_SHARDS = 6

# The draft run's Windows pick runs in up to this many shards, one job each (owner, 07:56 CST Dec 14 2026: "yeah split them", and
# 07:59: "you should for sure split that"). The split is balanced by recorded seconds, since a few class units there run many times
# longer than the rest: each item, the longest first, goes to the shard with the least so far. A stale number only unbalances the
# shards, and drops no test.
WINDOWS_SHARDS = 3
SECONDS_TABLE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "suite-seconds.json")

# The draft run's macOS pick runs in up to this many shards, one job each, balanced as the Windows pick is (owner, 14:55 CST Dec 21
# 2026: "explore more sharding opportunities for windows, mac, linux").
MACOS_SHARDS = 2


def shard_entries(runner, shards, commands=None):
    """The matrix entries of one sharded leg: one per shard. A shard's name carries the runner token the merge tool's
    DRAFT_TEST_JOB reads, and its place among the shards that run. With `commands`, each entry holds the map of its own files."""
    entries = []
    for n, shard in enumerate(shards, 1):
        entry = {"os": runner, "name": f"{runner}, shard {n} of {len(shards)}", "files": json.dumps(shard)}
        if commands is not None:
            entry["commands"] = json.dumps({f: commands[f] for f in shard})
        entries.append(entry)
    return entries


def linux_entries(files, commands):
    """The matrix entries of the Linux leg: one per non-empty shard of `files`, each with its own `commands` map. A file with a shard
    switch is split (switch_split), and the shards are balanced by the table's `files` rows. A file with no row counts the
    `linux_s` of its `windows_units` row, else `windows_unlisted_s`; a `windows_units` row's `s` is a Windows time, never read here."""
    if not files:
        return []
    items, switched = {}, {}
    table = seconds_table("Linux")
    try:
        for path in sorted(files):
            unit = table["windows_units"].get(path, {})
            row = table["files"].get(path, {"s": unit.get("linux_s", table["windows_unlisted_s"])})
            items[path] = (row_seconds(path, row, "Linux"), path)
            var = row_switch(path, row, "Linux")
            if var:
                switched[path] = var
    except (TypeError, AttributeError) as e:
        fail(f"cannot read {SECONDS_TABLE}, so the Linux split is unknown ({type(e).__name__}: {e})")
    items = switch_split(items, switched, LINUX_SHARDS)
    shards = balanced({item: items[item][0] for item in items}, LINUX_SHARDS)
    return shard_entries("ubuntu-latest", shards, {item: commands[entry] for item, (_, entry) in items.items()})


def seconds_table(leg):
    """SECONDS_TABLE as read from disk. A table that cannot be read exits 1, naming the `leg` whose split is unknown."""
    try:
        with open(SECONDS_TABLE, encoding="utf-8") as f:
            table = json.load(f)
        table["files"], table["windows_units"], table["windows_unlisted_s"]
    except (OSError, ValueError, KeyError, TypeError) as e:
        fail(f"cannot read {SECONDS_TABLE}, so the {leg} split is unknown ({type(e).__name__}: {e})")
    return table


def row_seconds(entry, row, leg):
    """The positive number of seconds of `row`; a row without one exits 1."""
    seconds = row.get("s") if isinstance(row, dict) else None
    if isinstance(seconds, bool) or not isinstance(seconds, (int, float)) or not seconds > 0:
        fail(f"{SECONDS_TABLE} gives {entry} the seconds {seconds!r}, so the {leg} split is unknown")
    return seconds


# A file's own shard variable, as a table row's `shard` names it. The run steps of lane-touched-tests.yml export only this form.
SWITCH_NAME = re.compile(r"[A-Z][A-Z0-9_]*_SHARD")


def row_switch(entry, row, leg):
    """The shard variable that `row` gives the whole file `entry` under `shard`, or None. Any other `shard` value, and one on a class
    unit, exits 1."""
    if "shard" not in row:
        return None
    var = row["shard"]
    if not isinstance(var, str) or not SWITCH_NAME.fullmatch(var) or UNIT_SEP in entry:
        fail(f"{SECONDS_TABLE} gives {entry} the shard {var!r}, so the {leg} split is unknown")
    return var


def switch_split(items, switched, count):
    """`items` ({item: (seconds, entry)}) with each file of `switched` ({path: shard variable}) cut into `path::VAR=i/n` items, each with
    its share of the seconds. One n holds for every such file: the one that makes the longest of `count` shards shortest, and the
    smallest of equals. It is at most twice `count`, since each more part costs one more start of the file. The shares leave out what a
    file runs whole in every part, so a part of such a file takes longer than its share."""
    if not switched:
        return items
    best = None
    for n in range(1, 2 * count + 1):
        plan = {}
        for item, (seconds, entry) in items.items():
            if item in switched:
                plan.update({f"{item}{UNIT_SEP}{switched[item]}={i}/{n}": (seconds / n, entry) for i in range(1, n + 1)})
            else:
                plan[item] = (seconds, entry)
        longest = max(sum(plan[i][0] for i in shard) for shard in balanced({i: plan[i][0] for i in plan}, count))
        if best is None or longest < best[0] - 1e-6:
            best = (longest, plan)
    return best[1]


def balanced(seconds, count):
    """shard_balance.balanced, the one home of the split by seconds (hooks/shard_balance.py). Imported on use: a copy of this script
    with no hooks folder beside it still loads."""
    hooks = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "hooks")
    if hooks not in sys.path:
        sys.path.append(hooks)
    import shard_balance
    return shard_balance.balanced(seconds, count)


def windows_items(files):
    """{item: (seconds, entry)} for the Windows pick `files`. An item is an entry, or, for a class unit whose `windows_units` row of
    SECONDS_TABLE has `parts` over 1, each `unit::i/parts` of it, with its share of the seconds; class-shard.py runs one; or, for a
    file whose row has `shard`, each part that switch_split cuts it into. An entry's
    seconds are its `windows_units` row's, else its `files` row's, else the table's `windows_unlisted_s`. A table that cannot be read, or a picked
    entry's row with no positive number of seconds or with `parts` it cannot run, exits 1. No files, and the table is not read."""
    items, switched = {}, {}
    if not files:
        return items
    table = seconds_table("Windows")
    try:
        units, rows, unlisted = table["windows_units"], table["files"], {"s": table["windows_unlisted_s"]}
        for entry in files:
            row = units.get(entry, rows.get(entry, unlisted))
            seconds, parts = row_seconds(entry, row, "Windows"), row.get("parts", 1)
            if type(parts) is not int or parts < 1 or (parts > 1 and not entry.startswith(CLASS_UNIT_SUITE + UNIT_SEP)):
                fail(f"{SECONDS_TABLE} gives {entry} the parts {parts!r}, so the Windows split is unknown")
            var = row_switch(entry, row, "Windows")
            if var:
                switched[entry] = var
            for i in range(1, parts + 1):
                items[entry if parts == 1 else f"{entry}{UNIT_SEP}{i}/{parts}"] = (seconds / parts, entry)
    except (TypeError, AttributeError) as e:
        fail(f"cannot read {SECONDS_TABLE}, so the Windows split is unknown ({type(e).__name__}: {e})")
    return switch_split(items, switched, WINDOWS_SHARDS)


def windows_entries(items):
    """The matrix entries of the Windows leg: one per non-empty shard of `items` (windows_items), balanced by their seconds."""
    return shard_entries("windows-latest", balanced({item: items[item][0] for item in items}, WINDOWS_SHARDS))


def macos_items(files):
    """{item: (seconds, entry)} for the macOS pick `files`. An item is an entry, or, for a file whose `files` row has `shard`, each part
    that switch_split cuts it into. An entry's seconds are its `files` row's `macos_s`, else that row's `s`, else `windows_unlisted_s`;
    the `windows_units` rows are Windows times and class units, so they are not read. No files, and the table is not read."""
    items, switched = {}, {}
    if not files:
        return items
    table = seconds_table("macOS")
    rows, unlisted = table["files"], {"s": table["windows_unlisted_s"]}
    if not isinstance(rows, dict):
        fail(f"{SECONDS_TABLE} holds no `files` map, so the macOS split is unknown")
    for entry in files:
        row = rows.get(entry, unlisted)
        timed = {**row, "s": row["macos_s"]} if isinstance(row, dict) and "macos_s" in row else row
        items[entry] = (row_seconds(entry, timed, "macOS"), entry)
        var = row_switch(entry, row, "macOS")
        if var:
            switched[entry] = var
    return switch_split(items, switched, MACOS_SHARDS)


def macos_entries(items):
    """The matrix entries of the macOS leg: one per non-empty shard of `items` (macos_items), balanced by their seconds."""
    return shard_entries("macos-latest", balanced({item: items[item][0] for item in items}, MACOS_SHARDS))


def leg_command(suite, word, texts):
    """The command the `word` leg runs the HEAVY `suite` with, or None when no job of that OS runs it on a line whose only leading
    words are shard words."""
    cmd, env = command_for(suite, texts[word], env_ok=word == "linux")
    return cmd if all(SHARD_ENV.fullmatch(w) for w in env) else None


def skip_no_line(suite, word):
    print(f"skip {suite} on {LABELS[word]}: no {LABELS[word]} job of {CI_PATH} runs it as a plain {' '.join(INTERPRETERS)} line")


def list_class_units(test, base, texts, lists, cmds):
    """List the classes of CLASS_UNIT_SUITE that the change reaches on each of EDITED_LEGS. -> the offence lines."""
    units, problems = None, []
    for word, _ in EDITED_LEGS:
        cmd = leg_command(test, word, texts)
        if cmd is None:
            skip_no_line(test, word)
            continue
        if units is None:
            units, problems = reached_units(test, base)
        for unit in units:
            cmds[word][unit] = cmd
            lists[word].append(unit)
            print(f"run {unit} on {word}")
    return problems


def guard_section_entries(sections, texts, cmds):
    """The matrix entries that run GUARD_SUITE on each of EDITED_LEGS with GUARD_SECTIONS set to the edited section files `sections`,
    so the suite runs the checks those files register and no other. An entry's name starts with its runner, which the merge tool's
    DRAFT_TEST_JOB reads. The Windows run step reads the command map of its OS, not the entry's, so the suite's command is added there.
    The paths are the pull request's text: the run job's export step checks them before they reach its env."""
    value = ",".join(sections)
    entries = []
    for word, runner in EDITED_LEGS:
        cmd = leg_command(GUARD_SUITE, word, texts)
        if cmd is None:
            skip_no_line(GUARD_SUITE, word)
            continue
        if word == "windows":
            cmds[word][GUARD_SUITE] = cmd
        print(f"run {GUARD_SUITE} with GUARD_SECTIONS={value} on {word}")
        entries.append({"os": runner, "name": f"{runner}, guard sections", "files": json.dumps([GUARD_SUITE]),
                        "commands": json.dumps({GUARD_SUITE: cmd}), "env": json.dumps({"GUARD_SECTIONS": value})})
    return entries


def mutate_entries(paths, base, deleted):
    """The Linux matrix entry that runs MUTATE_GUARD on the mutants a change adds or alters, as a list of one, when `paths` (the
    diff, deleted paths included) holds MUTATE_GUARD or a .py file directly under MUTANTS_DIR; else an empty list. A diff that
    deletes MUTATE_GUARD has nothing to run. MUTATE_SINCE is the merge base of `base` and HEAD. A merge base that cannot be read
    exits 1."""
    if MUTATE_GUARD in deleted or not any(
            p == MUTATE_GUARD or (os.path.dirname(p) == MUTANTS_DIR and p.endswith(".py")) for p in paths):
        return []
    since = git("merge-base", base, "HEAD").strip()
    print(f"run {MUTATE_GUARD} with MUTATE_SINCE={since} on linux")
    return [{"os": "ubuntu-latest", "name": "ubuntu-latest, added mutants", "files": json.dumps([MUTATE_GUARD]),
             "commands": json.dumps({MUTATE_GUARD: "python3"}), "env": json.dumps({"MUTATE_SINCE": since})}]


def flag(listed):
    return "true" if listed else "false"


def write_outputs(windows, macos, cmds, linux=(), extra=()):
    """`cmds` is {OS word: {test: command}}; a Linux list or command map left out is empty. `extra` is more Linux matrix entries."""
    files = sorted(set(windows) | set(macos))
    items = windows_items(windows)
    commands_windows = {**cmds["windows"], **{item: cmds["windows"][entry] for item, (_, entry) in items.items()}}
    mac_items = macos_items(macos)
    commands_macos = {**cmds["macos"], **{item: cmds["macos"][entry] for item, (_, entry) in mac_items.items()}}
    matrix = windows_entries(items) + macos_entries(mac_items)
    matrix += linux_entries(linux, cmds.get("linux", {})) + list(extra)
    lines = (f"files={json.dumps(files)}\nany={flag(files)}\n"
             f"files_windows={json.dumps(windows)}\nany_windows={flag(windows)}\n"
             f"files_macos={json.dumps(macos)}\nany_macos={flag(macos)}\n"
             f"matrix={json.dumps({'include': matrix})}\n"
             f"commands_windows={json.dumps(commands_windows)}\ncommands_macos={json.dumps(commands_macos)}\n"
             f"commands_linux={json.dumps(cmds.get('linux', {}))}\n")
    target = os.environ.get("GITHUB_OUTPUT")
    if target:
        with open(target, "a", encoding="utf-8", newline="\n") as f:
            f.write(lines)
    else:
        sys.stdout.write(lines)


def quiet_git(*args):
    """True when the git command exits 0. Its output is dropped: a failed read is no error here, the caller keeps the whole-diff pick."""
    return subprocess.run(["git", *args], capture_output=True).returncode == 0


def green_head_skip(tracked, cache):
    """True when the change since the newest earlier green draft head (env GREEN_HEAD) maps to no test, so this run selects none.
    The green head's own run proved everything up to it. Every doubt is False and keeps the whole-diff pick (decision
    ci-unknown-is-red): a GREEN_HEAD that is not a full hex sha, names no commit or is no ancestor of the end, a failed read, an
    empty delta, a file that is not plainly modified or deleted, a path that is not .md, a path of GREEN_HEAD_REFUSED or
    GUARD_TRIGGERS, or a path that maps to any test. The delta runs to PR_HEAD, the pull request's own head, when that is a full hex commit and an ancestor of HEAD
    (HEAD is the merge commit, which holds the base's changes too), else to HEAD, as ci-scope.sh does. A deleted path counts by its old name."""
    green = os.environ.get("GREEN_HEAD", "").strip()
    if not FULL_SHA.match(green):
        return False
    end = "HEAD"
    pr_head = os.environ.get("PR_HEAD", "").strip()
    if FULL_SHA.match(pr_head) and quiet_git("cat-file", "-e", f"{pr_head}^{{commit}}") and quiet_git("merge-base", "--is-ancestor", pr_head, "HEAD"):
        end = pr_head
    if not quiet_git("cat-file", "-e", f"{green}^{{commit}}") or not quiet_git("merge-base", "--is-ancestor", green, end):
        return False
    r = subprocess.run(["git", "diff", "--name-status", "--no-renames", "-z", f"{green}..{end}"], capture_output=True)
    if r.returncode:
        return False
    fields = r.stdout.decode(errors="replace").split("\0")
    if fields[-1:] == [""]:
        fields.pop()
    if not fields or len(fields) % 2:
        return False
    delta = [(fields[i], fields[i + 1]) for i in range(0, len(fields), 2)]
    # Only .md paths: the pick below does not see every test that runs a script, such as an extensionless one.
    if any(code not in ("M", "D") or not path.endswith(".md") or path in GREEN_HEAD_REFUSED or path in GUARD_TRIGGERS for code, path in delta):
        return False
    paths = sorted(path for _, path in delta)
    if any(candidates(path, tracked, cache=cache) or reason(path, HEAVY) for path in paths):
        return False
    print(f"touched-tests: green head {green}: the change since it ({', '.join(paths)}) has no test that maps to it, so this run selects none")
    return True


def linux_command(path, root_npm=False):
    """(command, None) when Linux CI can run the whole file `path` (from the repo root, the current folder), else
    (None, why). The one home of that read: the queue's `draft_run_takes` and `ci_proves_red`, and pending-red-runs.py, ask it.
    `root_npm` says the run asked about has the root `npm ci` packages: the draft run does, a red run in a copy does not."""
    heavy = reason(path, HEAVY)
    if not is_test(path):
        return None, "it is not a test file by name"
    if heavy and path not in PLAIN_HEAVY:
        return None, heavy
    setup = reason(path, NEEDS_SETUP) or reason(path, LINUX_NEEDS_SETUP) or (None if root_npm else reason(path, ROOT_NPM_SUITES))
    if setup:
        return None, setup
    command, env = command_for(path, os_runs()["linux"], env_ok=True)
    if command is None:
        return None, f"no Linux job of {CI_PATH} runs it"
    if env:
        return None, LINUX_ENV_PREFIX_WHY.format(words=" ".join(env))
    return command, None


def lint_job_rows():
    """A SuiteStep for each suite step of a lint job of checks.yml at HEAD. workflow_steps.lint_family names those jobs; they start on
    a draft, where checks.yml skips the heavy jobs."""
    steps, text = steps_home(), git("show", f"HEAD:{CI_PATH}")
    return [steps.SuiteStep(0, steps.job_if(text, job), steps.step_key(step, "if"), set(steps.suite_paths(step)), False)
            for job in steps.lint_family(steps.MERGE_CONFIG) for step in steps.step_blocks(steps.job_block(text, job) or "")
            if steps.suite_paths(step)]


def docs_outs(paths):
    """The scope outputs .github/scripts/ci-scope.sh writes on a draft for `paths`, every one under docs/, or None when it fails or
    hangs. Such a diff gets no flag from its picks, so the script's table alone says which steps start. BASE_SHA=HEAD: no added file
    is read, so no flag is on that CI leaves off. Cost: one run of the script, on a docs-only diff alone."""
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
    sys.path.append(os.path.join(root, "hooks"))
    import _nowindow
    import git_bash
    with tempfile.TemporaryDirectory() as folder:
        out = os.path.join(folder, "outputs")
        env = dict(os.environ, EVENT="pull_request", DRAFT="true", BASE_SHA="HEAD", SCOPE_FILES="\n".join(paths), GITHUB_OUTPUT=out,
                   GREEN_HEAD="", PR_HEAD="", REPO="")
        code, log, stopped = _nowindow.run_until_hang([git_bash.find_git_bash() or "bash", ".github/scripts/ci-scope.sh"],
                                                      cwd=root, env=env, stdin=subprocess.DEVNULL)
        if code != 0 or stopped or not os.path.isfile(out):
            print(f"ci-scope.sh gave no flags (exit {code}), so no lint job is taken to run a test:\n{log}")
            return None
        with open(out, encoding="utf-8") as f:
            return dict(line.split("=", 1) for line in f.read().splitlines() if "=" in line)


def lint_job_takes(test, rows, docs, outs):
    """True when a lint job runs `test` on this draft. A diff with a path outside docs/ starts every lint-job step of a test it
    reaches. A diff wholly under docs/ (`docs`) may not, so each step of the test must start on `outs` (docs_outs)."""
    own = [row for row in rows if test in row.suites]
    if not own or not docs:
        return bool(own)
    return outs is not None and all(steps_home().step_starts(row, outs, "pull_request") for row in own)


def diff_base():
    """The commit every diff of this run starts from. The job's checkout is the pull request merged with the current main, so HEAD has
    two parents: HEAD^1 is the main tip it merged onto, and HEAD^2 the pull request's head. BASE_SHA is the commit the pull request
    opened on, and main has moved past it, so a diff from BASE_SHA lists what main changed since as the pull request's edit. A merge
    HEAD diffs from its first parent. Any other HEAD diffs from BASE_SHA. A base that is unset or names no commit stops the job."""
    parents = git("rev-list", "--parents", "-n", "1", "HEAD").split()[1:]
    if len(parents) == 2:
        base = "HEAD^1"
    else:
        base = os.environ.get("BASE_SHA", "").strip()
        if not base:
            fail("BASE_SHA is not set: the diff is unknown, so no test list can be trusted")
    if not quiet_git("cat-file", "-e", f"{base}^{{commit}}"):
        fail(f"the diff base {base} names no commit in this checkout: the diff is unknown, so no test list can be trusted")
    return base


def main():
    base = diff_base()
    fields = git("diff", "--name-status", "--no-renames", "-z", f"{base}...HEAD").split("\0")  # status, path, status, path, ...
    status = {fields[i + 1]: fields[i] for i in range(0, len(fields) - 1, 2) if fields[i + 1]}
    tracked = set(git("ls-tree", "-r", "--name-only", "-z", "HEAD").split("\0")) - {""}
    touched = sorted(p for p in status if p in tracked)
    deleted = sorted(p for p in status if status[p] == "D")  # gone at HEAD, so it selects by its old name only
    selected = set()
    cache = {}  # one profile of each tracked file, for every path and for the added-file read
    if green_head_skip(tracked, cache):
        write_outputs([], [], {"windows": {}, "macos": {}, "linux": {}})
        return
    for path in touched:
        found = sorted(candidates(path, tracked, cache=cache))
        print(f"touched {path} -> {', '.join(found) if found else 'no test file maps to it'}")
        selected |= set(found)
    for path in deleted:
        # candidates returns a test or HEAVY name as itself, and the tracked filter drops it: a deleted file is never selected.
        found = sorted(c for c in candidates(path, tracked, cache=cache) if c in tracked)
        print(f"deleted {path} -> {', '.join(found) if found else 'no test file maps to it'}")
        selected |= set(found)
    # An added .md under docs/ picks no scope reader, as in mutate_guard.queue_pick.
    added = [path for path in touched if status[path] == "A" and not (path.startswith("docs/") and path.endswith(".md"))]
    if added:
        found = sorted(added_candidates(tracked, cache=cache))
        print(f"added {', '.join(added)} -> {', '.join(found) if found else 'no test file reads the scope script'}")
        selected |= set(found)
    reached = {}  # suite of REACHED_SUITES -> the changed product paths it is built from
    for suite, paths in REACHED_SUITES:
        changed = sorted(p for p in touched + deleted if any(fnmatch.fnmatchcase(p, glob) for glob in paths))
        if changed and suite in tracked:
            reached[suite] = changed
    # A reached suite that nothing else selects is added for the Linux leg alone: macOS keeps its own pick.
    linux_only = set(reached) - selected
    selected |= set(reached)
    texts = os_runs()
    changed_paths = touched + deleted
    docs = bool(changed_paths) and all(path.startswith("docs/") for path in changed_paths)
    lint_rows, outs = lint_job_rows(), docs_outs(changed_paths) if docs else None
    lists = {word: [] for word in texts}
    cmds = {word: {} for word in texts}
    offences = []
    linux_skips = {}  # test -> why the Linux leg skips a test its checks.yml job runs
    sections = []  # the edited tests/guard section files
    for test in sorted(selected):
        edited = test in touched
        heavy = reason(test, HEAVY)
        why = heavy or reason(test, NEEDS_SETUP)
        if heavy and test.endswith(".py") and edited:
            offences += heavy_offences(test, base)
        if why and test not in PLAIN_HEAVY:
            print(f"skip {test}: {why}")
            if edited and test == CLASS_UNIT_SUITE:
                offences += list_class_units(test, base, texts, lists, cmds)
            elif edited and fnmatch.fnmatchcase(test, SECTION_GLOB) and test.endswith(".py"):
                sections.append(test)
            continue
        for word in texts:
            cmd, env = command_for(test, texts[word], env_ok=word == "linux")
            if cmd is None:
                continue
            if word == "linux" and (env or reason(test, LINUX_NEEDS_SETUP)):
                linux_skips[test] = LINUX_ENV_PREFIX_WHY.format(words=" ".join(env)) if env else reason(test, LINUX_NEEDS_SETUP)
                continue
            cmds[word][test] = cmd
        on = [word for word in texts if word in cmds and test in cmds[word]]
        if not on and test in linux_skips:
            print(f"skip {test} on Linux: {linux_skips[test]}; the full checks job runs it")
            continue
        if not on:
            print(f"skip {test} on {' and '.join(texts)}: no CI job runs it on Windows, macOS or Linux ({CI_PATH})")
            continue
        shared = shared_on_macos(test)
        listed = []
        for word in texts:
            if word == "linux" and test in linux_skips:
                print(f"skip {test} on Linux: {linux_skips[test]}; the full checks job runs it")
                continue
            if word not in on:
                print(f"skip {test} on {word}: {CI_PATH} runs it on no {LABELS[word]} job")
                continue
            if word == "linux":
                left = "a lint job of checks.yml runs it on this draft" if lint_job_takes(test, lint_rows, docs, outs) else None
            elif word == "windows":
                left = None if edited else UNEDITED_WHY
            elif test in linux_only:
                left = "listed for a change to a path it is built from, on the Linux leg alone"
            elif heavy:
                left = heavy
            else:
                left = shared and f"not a macOS subject ({shared}), so a lane's macOS leg leaves it to the batch's macOS run"
            if left:
                del cmds[word][test]
                print(f"skip {test} on {word}: {left}")
            else:
                lists[word].append(test)
                listed.append(word)
        if listed:
            print(f"run {test} on {' and '.join(listed)}")
        if test == GUARD_FUZZ_SUITE and test in reached and not edited and "linux" in listed:
            cmds["linux"][test] = " ".join([cmds["linux"][test], "--modules", *reached[test]])
    if offences:
        for line in offences:
            print(f"touched-tests: {line}", file=sys.stderr)
        sys.exit(1)
    # After the offences: a section file that cannot be parsed stops the suite's load, and its offence line says why.
    guard = guard_section_entries(sections, texts, cmds) if sections else []
    write_outputs(lists["windows"], lists["macos"], cmds, lists["linux"], guard + mutate_entries(touched + deleted, base, deleted))


if __name__ == "__main__":
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "hooks"))
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    main()
