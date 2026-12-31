#!/usr/bin/env python3
"""Check how well a repository picks the tests of a change (skill ci-hygiene). Standard library only.

    python3 skills/ci-hygiene/pick_check.py --root <repo> [--profile NAME | --profile-file JSON] [--count 20]
                                            [--replay-only] [--also PATH]...
                                            [--every-code-file]

It reads the newest `--count` changes of origin's default branch and runs the profile's `select` once per
changed file that is not `.md`, one run per core at most. The stored runs share those answers. The profile is a replay
profile of hooks/mutate_guard.py. The tests of its `pick_only` parts cover a path, and do not count in the totals of
`shared` and `skip-any`. A path of `NEEDS_NO_TEST`, a profile's own lockfile aside, is no `no-rule`.
`--also PATH` picks a path whether or not a change holds it, once, and judges it as `shared` does: `also: <path>
<picked>/<total> wide` or `narrow`, `also: <path> no rule` when the path runs every test because no part names a test
for it or the picker answers `all:`, or `also: <path> gone` when HEAD does not hold it. An `all:` answer also gives
`note: <path> all: <reason>`. A listed test that does not exist gives `missing-test`, as for a changed path. It changes
no other line. A failed select gives `select-failed` and no `also` line.
`--every-code-file` also asks each code file that HEAD holds, whether or not a change holds it, and judges it as a
changed path is judged. Code is what `lint/code_check_standard.json` names by suffix or first line, the NOT_ASKED rows
aside, or what a part's `code` matches. Not asked: a test of the profile, a file under the layout's design folder, and
every other path (data, SQL, templates, Excel macros, Dockerfile, Makefile, a language that the standard does not list and no part's
`code` matches). A test that over half the tests import is not seen. It
prints one `every-code-file` line that counts them. `skip-any` still reads the changes alone. Cost: one `select` process
per code file, with no time cap (a picker that takes many paths is asked in runs of many).
It also replays the stored red runs of that profile, `skills/ci-hygiene/red_runs/<run id>.json` under `--root`:
`pick-miss` when today's pick of the run's changes leaves a failed test out, `stale-case` when a stored test or
changed path is gone. claude_settings picks by the checkout's `queue_pick`, any other profile by its `select`,
with the `.md` paths left out unless every path is `.md`. The replay judges the picker, not the whole run, so a
run that ran every test is judged the same. Only failures that the run's change caused are stored. `--replay-only`
replays them and reads no history. `--profile-file` replays none and says so.
It asks each planted defect of `.github/known-defects.json` too: `pick-miss` when the pick of the defect's file
leaves out the suite of its `argv`, `stale-case` when its file or suite cannot be read. A select line `all: <reason>`
with no suite beside it picks every test: it is no miss, and a `note` gives the reason.
It writes no file. Run it on a checkout that holds origin's default branch. Progress goes to stderr.
A config path of `CHECKED_BY` that picks no test is `checked-by`, not `no-rule`. For zizmor and code-check, only
when a step of the checkout's workflows runs the check on a change. A changed path that HEAD does not hold is no
`no-rule` and no `shared`: `gone` counts them. A profile's lockfile, or
the package.json beside a package-lock.json, that picks every test is `every-test`, not `shared`.
Exit 0: a complete report. Exit 1: a select failed, a listed test is missing, or a stored run or a planted defect is
missed. Exit 2: the report, a stored run or a planted defect could not be read, the picker of the stored runs failed,
or a stored run or a planted defect is stale. A
non-zero exit is never a pass. A `missing-test` or `pick-miss` line is a real finding. Any other non-zero exit is
unknown.
"""
import argparse
import fnmatch
import functools
import json
import os
import re
import subprocess
import sys
from concurrent.futures import Future, ThreadPoolExecutor

sys.dont_write_bytecode = True  # the check writes no file
# The skill folder is a link into the checkout, so the hooks and lint sit beside its real path.
HOME = os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
sys.path[:0] = [os.path.join(HOME, "hooks"), os.path.join(HOME, "lint")]
import guard_pointer  # noqa: E402  the one reader of the pointer checkout

if __name__ == "__main__":
    guard_pointer.run_from_pointer(__file__)  # before the imports that an installed copy cannot make
import _nowindow  # noqa: E402
import check_comment_narration  # noqa: E402  the home of which language a file is
from all_jobs_passed_rules import job_key, needs_of, steps_part, unwrap, yaml_scalar  # noqa: E402
from guard_core import basename, resolve_command, segment_tokens, split_segments, strip_heredoc_bodies, strip_redirections  # noqa: E402
from workflow_steps import job_block, job_names, run_body, step_blocks, step_key  # noqa: E402
import layout  # noqa: E402  the home of the design folder's path
import limits  # noqa: E402  the home of an outsider's number
import mutate_guard  # noqa: E402  the home of REPLAY_PROFILES and WHOLE_TREE_SUITES
import mutate_shared  # noqa: E402
from select_words import select_argv, takes_many  # noqa: E402
from shared_names import LOCK_FILES, SETTINGS_REPO, VERSION_HOME_FILES  # noqa: E402

BATCH_MERGE = re.compile(r"^Merge pull request #\d+ from [^/\s]+/batch-")
OWN_PROFILE = "claude_settings"  # the one profile whose repository has a WHOLE_TREE_SUITES list
MOST_PATH_CHARS = limits.limit("windows-cmdline-chars") // 2  # paths of one run of many; the rest holds the command words
MOST_SELECTS = 8  # the most selects at once: each is a process of its own, on a computer other sessions share
RED_RUNS = os.path.join("skills", "ci-hygiene", "red_runs")  # under --root: the stored red runs that checkout replays
KNOWN_DEFECTS = ".github/known-defects.json"  # under --root: the planted defects that `mutate_guard --known-defects` replays
# The home of the records-only rule: the case arm that names the record folders, and the arm that names the records it
# counts as unmapped. Both are read from this script's own checkout.
SCOPE_SCRIPT = os.path.join(HOME, mutate_guard.SCOPE_SCRIPT)
RECORD_ARM = re.compile(r'^\s*case "\$f" in ([^\s()]+)\) ;; \*\) records_only=0 ;; esac', re.M)
UNMAPPED_ARM = re.compile(r"^\s*([^\s()*]+)\) unmapped=1 ;;", re.M)
# Runs the picker of the checkout argv[1] on the changes of each stored run file that follows, and prints one JSON line.
# A process of its own, so the checkout's mutate_guard and the modules beside it load, not this script's. The cases share
# one parse of each file.
PICKER = """
import functools, json, os, sys
sys.path.insert(0, os.path.join(sys.argv[1], "hooks"))
import mutate_guard
if hasattr(mutate_guard, "_load_profile"):
    mutate_guard._load_profile = functools.lru_cache(maxsize=None)(mutate_guard._load_profile)
picks = []
for path in sys.argv[2:]:
    with open(path, encoding="utf-8") as handle:
        pick = mutate_guard.queue_pick([tuple(change) for change in json.load(handle)["changes"]], sys.argv[1])
    picks.append(None if pick is None else sorted(pick))
print(json.dumps({"picks": picks, "always": list(mutate_guard.WHOLE_TREE_SUITES),
                  "free": list(getattr(mutate_guard, "RECORD_FREE_SUITES", ()))}))
"""


# Every `kind: ...` line a report prints. lint/compliance_probes.py reads a line of any other kind as unknown.
LINE_KINDS = ("changes", "skip-any", "no-rule", "shared", "checked-by", "gone", "every-test", "whole-tree",
              "select-failed", "missing-test", "pick-miss", "stale-case", "note", "replayed", "also",
              "every-code-file")
# The languages of the standard that --every-code-file leaves out: text that another program loads, such as a frozen
# migration, a template or an Excel macro.
NOT_ASKED = ("sql", "jinja", "vba")
WORKFLOW_PATH = r"\.github/workflows/[^/]+\.ya?ml"
# The config paths that a shared check reads: (path pattern, the check).
CHECKED_BY = (
    (WORKFLOW_PATH, "zizmor"),
    (r"\.github/dependabot\.yml", "zizmor"),
    (r"\.code-check\.json", "code-check"),
    (r"\.claude/layout-extras\.json", "layout probe"),
    (r"\.github/stamp\.json", "ci probe and merge tool"),
    (r"\.claude/shoot\.json", "design probe and bin/shoot"),
    (r"\.claude/screens-ios\.json", "design probe and bin/screen-check"),
) + tuple((re.escape(name), "tool-versions probe") for name in VERSION_HOME_FILES)
# The paths that need no test: a .gitignore and a package manager's lock file. A mockup is one too (`needs_no_test`).
NEEDS_NO_TEST = r"(?:.*/)?(?:%s)" % "|".join(map(re.escape, (".gitignore",) + LOCK_FILES))
# The checks of CHECKED_BY that run only where a workflow step runs them: check -> the `uses:` values that do in any
# repository. In claude-settings itself, `$/actions/<check>` does too.
STEP_CHECKS = {check: r"^%s/actions/%s@[^@\s]+$" % (re.escape(SETTINGS_REPO), check) for check in ("zizmor", "code-check")}
STEP_CHECKS["zizmor"] += r"|^zizmorcore/zizmor-action@"  # zizmor's own action
CHANGE_EVENTS = {"pull_request", "push", "merge_group"}  # a workflow with none of these, and no caller, checks no change
LOCAL_CALL = r"(?:\./|\$/)(%s)" % WORKFLOW_PATH  # a job's `uses:` of a reusable workflow of its own repository


class Unread(Exception):
    """The report could not be read."""


def profile_of(args):
    """(name or None for a file, parts) of the profile this run reads. A part with no product file (`NO_PRODUCT`) is
    left out, not given a selector: its tests would grow the total that `shared:` is measured against and hide a finding."""
    name = args.profile
    if not name and not args.profile_file:
        url = mutate_shared._git(args.root, "remote", "get-url", "origin").strip().rstrip("/")
        last = re.split(r"[/:\\]", url)[-1]
        name = (last[:-4] if last.endswith(".git") else last).replace("-", "_")
        if name not in mutate_guard.REPLAY_PROFILES:
            raise Unread("no profile named %s (pass --profile or --profile-file)" % name)
        args.profile = name
    profile = mutate_guard.load_profile(args)
    parts = list(profile["parts"].values()) if "parts" in profile else [profile]
    parts = [part for part in parts if not (isinstance(part, dict) and part.get("code") == mutate_guard.NO_PRODUCT)]
    if not parts or not all(isinstance(part, dict) and part.get("tests") and part.get("select") for part in parts):
        raise Unread("the profile needs `tests` and `select` in each part")
    return name, parts


def changes(root, count):
    """The changed paths of each of the newest `count` judged changes of origin's default branch."""
    log = mutate_shared._git(root, "log", "--first-parent", "--format=%H%x1f%P%x1f%s", "refs/remotes/origin/HEAD", "--")
    shallow = mutate_shared._git(root, "rev-parse", "--is-shallow-repository").strip() == "true"
    found = []
    for line in log.split("\n"):
        if len(found) == count:
            break
        if not line:
            continue
        sha, parents, subject = line.split("\x1f", 2)
        if BATCH_MERGE.match(subject):
            continue
        if shallow and not parents:
            raise Unread("the git history is shallow: fetch more of it")
        names = mutate_shared._git(root, "log", "-1", "--diff-merges=first-parent", "--name-only", "--no-renames",
                                   "--format=", "-z", sha)
        paths = [name.lstrip("\n") for name in names.split("\0") if name.strip("\n")]
        if any(not path.endswith(".md") for path in paths):
            found.append([path for path in paths if not path.endswith(".md")])
    if not found:
        raise Unread("no change to judge on origin's default branch")
    return found


def run_select(root, command, paths):
    """(the output of `command` for `paths`, None), or (None, why it failed). The reason names the command for the
    first path alone."""
    argv = select_argv(command, *paths)
    shown = " ".join(select_argv(command, paths[0]))
    try:
        # Its own process group, which `request_stop` can kill from another thread, under the hang stop alone.
        code, output, hung = mutate_shared.run_in_group(argv, root, stderr=sys.stderr, beat=False)  # stdout is the report
    except (OSError, RuntimeError) as error:  # RuntimeError: the run was stopped
        return None, "did not run (%s): %s" % (error, shown)
    if hung or code != 0:
        return None, "%s: %s" % ("hung" if hung else "exited %d" % code, shown)
    return output, None


def select(root, command, path):
    """(the lines `command` prints for `path`, None), or (None, why it failed)."""
    output, why = run_select(root, command, [path])
    if why:
        return None, why
    header = "== " if takes_many(command) else None  # it names the one path asked, and is no part of the answer
    return [line.strip() for line in output.splitlines()
            if line.strip() and not (header and line.startswith(header))], None


def select_many(root, command, paths, alone):
    """{path: a future of what `select` answers for it}, from one run of a command that `takes_many`. A path that the
    run does not answer after its own `== ` line, and each path of a failed run, is asked by `alone(path)`, which
    starts that ask and returns its future. A failed ask then names its own path."""
    output, why = run_select(root, command, paths)
    found, lines = {}, []
    for line in [] if why else output.splitlines():
        if line.startswith("== "):
            lines = found.setdefault(line[3:], [])
        elif line.strip():
            lines.append(line.strip())
    answers = {}
    for path in paths:
        if path in found:
            answers[path] = Future()
            answers[path].set_result((found[path], None))
        else:
            answers[path] = alone(path)  # not waited for here: this run holds a place in the pool
    return answers


class Shared:
    """One path's answer in a run of many, read as a future is."""

    def __init__(self, run, path):
        self.run, self.path = run, path

    def result(self):
        return self.run.result()[self.path].result()


def swallowed(segments, ends, at):
    """True when a `||` later in the list of segment `at` may turn its failure into success: any fallback other than
    `false` or a non-zero `exit`."""
    while ends[at] in ("|", "&&", "||"):
        after = next((n for n in range(at + 1, len(segments)) if segments[n].strip()), None)
        if after is None:
            break
        words = segment_tokens(strip_redirections(segments[after])) or []
        if ends[at] == "||" and not (words[:1] == ["false"] or (words[:1] == ["exit"] and words[1:2] not in ([], ["0"]))):
            return True
        at = after
    return False


def runs_zizmor(script):
    """True when a command of the shell text `script` runs zizmor, by name or through `pipx run` or `uvx`, and its
    failure fails the step. `--version` and `--help` run no audit."""
    ends = []
    segments = split_segments(strip_heredoc_bodies(script), ends)
    for at, segment in enumerate(segments):
        words = segment_tokens(strip_redirections(segment)) or []
        start = resolve_command(words)
        if start is None:
            continue
        command, rest = basename(words[start]), words[start + 1:]
        if command == "pipx" and rest[:1] == ["run"]:
            command, rest = "uvx", rest[1:]
        if command == "uvx":
            command = next((word for word in rest if not word.startswith("-")), "")
        if (re.split(r"[@=]", command)[0] == "zizmor" and not {"--version", "-V", "--help", "-h"} & set(rest)
                and not swallowed(segments, ends, at)):
            return True
    return False


def never_runs(condition):
    """True when an `if:` value is the literal false."""
    return unwrap(condition) == "false"


def may_fail(value):
    """True when a `continue-on-error:` value is not shown to be false."""
    return unwrap(value) not in (None, "false")


def running_jobs(text):
    """The job blocks of a workflow that can run: no literal false `if:`, and no need of such a job unless the job's own
    `if:` holds a status function that runs it anyway."""
    blocks = {job: job_block(text, job) for job in job_names(text)}
    off = {job for job, block in blocks.items() if never_runs(job_key(block, "if"))}
    while True:
        more = {job for job, block in blocks.items() if job not in off and off & set(needs_of(block) or [])
                and not re.search(r"\b(?:always|cancelled|failure)\(\)", job_key(block, "if") or "")}
        if not more:
            return [block for job, block in blocks.items() if job not in off]
        off |= more


def is_settings_repo(root):
    """True when the origin of the checkout at `root` is claude-settings, on any host."""
    try:
        url = mutate_shared._git(root, "remote", "get-url", "origin").strip().rstrip("/")
    except ValueError:  # no origin
        return False
    url = url[:-4] if url.endswith(".git") else url
    return "/".join(re.split(r"[/:\\]", url)[-2:]).lower() == SETTINGS_REPO.lower()


def step_checks(root, tracked):
    """The checks of STEP_CHECKS that a step runs on a change: in a tracked workflow with a CHANGE_EVENTS trigger, or
    one that such a workflow calls. A workflow that cannot be read runs none."""
    from compliance_probes import ci_triggers, uncommented  # lazy: it reads this module's LINE_KINDS
    texts, events = {}, {}
    for path in tracked:
        if not re.fullmatch(WORKFLOW_PATH, path):
            continue
        try:
            with open(os.path.join(root, path), encoding="utf-8") as handle:
                texts[path] = handle.read()
        except (OSError, UnicodeError):
            continue
        events[path] = set(ci_triggers("\n".join(uncommented(texts[path]))) or ())
    own = is_settings_repo(root)
    found = set()
    live = [path for path in texts if events[path] & CHANGE_EVENTS]
    for path in live:  # grows by the reusable workflows that a live job calls
        for block in running_jobs(texts[path]):
            if may_fail(job_key(block, "continue-on-error")):
                continue
            call = re.fullmatch(LOCAL_CALL, job_key(block, "uses") or "")
            if call and "workflow_call" in events.get(call.group(1), ()) and call.group(1) not in live:
                live.append(call.group(1))
            for step in step_blocks(steps_part(block)):
                if never_runs(step_key(step, "if")) or may_fail(step_key(step, "continue-on-error")):
                    continue
                uses, run = yaml_scalar(step_key(step, "uses") or ""), run_body(step) or ""
                found.update(check for check, pattern in STEP_CHECKS.items()
                             if re.search(pattern, uses) or (own and uses == "$/actions/" + check))
                if run == step_key(step, "run"):  # a one-line value: drop its quotes and YAML comment
                    run = yaml_scalar(run)
                if runs_zizmor(run):
                    found.add("zizmor")
    return found


def test_reader(root, parts):
    """(is_test, the tracked paths that are tests of any part)."""
    tracked = mutate_shared._git(root, "ls-files", "-z").split("\0")
    known = set(tracked)
    kept = {}  # (suite_filter, path) -> is a suite: each read is a `git` run

    def is_test(part, path):
        """`path` matches the part's `tests`, and its `suite_filter` does not drop it. A deleted path has no text to read."""
        if not re.search(part["tests"], path):
            return False
        key = repr(part.get("suite_filter")), path
        try:
            if path in known and key not in kept:
                kept[key] = mutate_shared._is_suite(root, "HEAD", part, path)
            return path not in known or kept[key]
        except (KeyError, TypeError) as error:  # `_is_suite` reads the filter's keys, value types and `keep` name
            raise Unread("the profile is malformed: its suite_filter has a missing key, a wrong type or an unknown filter: %s"
                         % error)

    every = {path for path in tracked if any(is_test(part, path) for part in parts)}
    if not every:
        raise Unread("no tracked file matches the profile's `tests`")
    return is_test, every


def code_files(root, parts, held, every):
    """The paths of `held` that --every-code-file asks, sorted. `every`: the tests of the profile."""
    try:
        std = check_comment_narration.load_standard()
    except check_comment_narration.Unread as error:
        raise Unread("the code languages cannot be read: %s" % error)
    names = [name for name in std["languages"] if name not in NOT_ASKED]
    try:
        designs = tuple(folder + "/" for folder in layout.candidates(root, "design"))
    except layout.LayoutError:  # a layout that cannot be read leaves no folder out
        designs = ()
    return sorted(path for path in held - every - {""} if not path.startswith(designs) and (
        any(re.search(part["code"], path) for part in parts if part.get("code"))
        or check_comment_narration.language_of(os.path.join(root, path), std, names)))


def needs_no_test(root, path):
    """True for a path of NEEDS_NO_TEST, or a mockup: an .html file, or a file of a `mockups` folder, under the layout's
    design folder. A layout that cannot be read excuses no mockup."""
    if re.fullmatch(NEEDS_NO_TEST, path):
        return True
    if "mockups/" not in path and not path.endswith(".html"):
        return False
    try:
        designs = layout.candidates(root, "design")
    except layout.LayoutError:
        return False
    return any(re.fullmatch(re.escape(design) + r"/(?:(?:.*/)?mockups/.*|.*\.html)", path) for design in designs)


class Selects:
    """The `select` asks of one run: each (command, path) is asked once, at most one run per core at a time. Leaving the block
    on an error stops the asks still running: a failed read or a signal leaves no process behind."""

    def __init__(self, root):
        self.root, self.asked = root, {}

    def __enter__(self):
        self.pool = ThreadPoolExecutor(min(mutate_shared.job_count(), os.cpu_count() or 1, MOST_SELECTS))
        return self

    def __exit__(self, error, *_rest):
        if error is not None:
            mutate_shared.request_stop()  # kills each running group, and no other starts
        self.pool.shutdown(cancel_futures=True)
        if error is not None:
            mutate_shared.clear_stop()

    def ask(self, command, path):
        """Start the run if none has, and return it."""
        if (command, path) not in self.asked:
            self.asked[command, path] = self.pool.submit(select, self.root, command, path)
        return self.asked[command, path]

    def ask_all(self, command, paths):
        """`ask` of each path. A command that takes many paths reads the repository once for all of them."""
        new = [path for path in dict.fromkeys(paths) if (command, path) not in self.asked]
        while new and takes_many(command):  # a command line holds 32767 characters on Windows
            size, count = 0, 0
            while count < len(new) and (not count or size + len(new[count]) < MOST_PATH_CHARS):
                size, count = size + len(new[count]) + 3, count + 1
            batch, new = new[:count], new[count:]
            if len(batch) == 1:
                self.ask(command, batch[0])
                continue
            alone = functools.partial(self.pool.submit, select, self.root, command)
            run = self.pool.submit(select_many, self.root, command, batch, alone)
            self.asked.update(((command, path), Shared(run, path)) for path in batch)
        for path in new:
            self.ask(command, path)

    def answer(self, command, path):
        return self.ask(command, path).result()


def cannot_tell(line):
    """True for a picker's `all: <reason>` line. `all::family` is a family line of a file named `all`."""
    return line.startswith("all:") and not line.startswith("all::")


def path_tests(root, parts, path, is_test, answer, said=None):
    """(tests, select-failed lines, missing-test lines) for one changed path, `answer(command, path)` being `select`'s
    result. tests is None when the path runs every test: no part names a test for it, a select failed, or a select
    answered `all:` with no suite beside it for a path that is no test. Such an answer adds (path, line) to `said`."""
    answers = {}  # parts that share one select command share its one run
    chosen, covered, failed, missing = set(), False, [], set()
    for part in parts:
        command = tuple(part["select"])
        if command not in answers:
            answers[command] = answer(command, path)
            if answers[command][1]:
                failed.append("select-failed: %s %s" % (path, answers[command][1]))
        lines, why = answers[command]
        if why:
            continue
        for line in lines:
            if cannot_tell(line):
                continue
            suite = mutate_shared.split_suite(line)[0]
            if not re.search(part["tests"], suite):
                continue
            if not os.path.isfile(os.path.join(root, suite)):
                missing.add("missing-test: %s: %s" % (path, line))
            elif is_test(part, suite):
                chosen.add(suite)
                covered = True
    if any(is_test(part, path) for part in parts):
        chosen.add(path)
        covered = True
    every_test = set()
    for command, (lines, _) in answers.items():
        reasons = [line for line in lines or [] if cannot_tell(line)]
        files = [mutate_shared.split_suite(line)[0] for line in lines or [] if not cannot_tell(line)]
        # The list stands only beside a suite: a file that `tests` matches and the checkout holds.
        if reasons and not any(re.search(part["tests"], file) and os.path.isfile(os.path.join(root, file))
                               for file in files for part in parts if tuple(part["select"]) == command):
            every_test.update(reasons)
    if said is not None:
        said.update((path, line) for line in every_test)
    every = every_test and not any(is_test(part, path) for part in parts)  # a test still picks itself
    return (chosen if covered and not failed and not every else None), failed, missing


def planted_defects(root):
    """(the entries of the defect list of `root`, the line that says why there is none or None)."""
    path = os.path.join(root, KNOWN_DEFECTS)
    if not os.path.exists(path):
        return [], "note: no %s, so no planted defect was asked" % KNOWN_DEFECTS
    try:
        with open(path, encoding="utf-8") as handle:
            defects = json.load(handle)
        if not isinstance(defects, list):
            raise ValueError("the top level is not a list")
    except (OSError, ValueError) as error:
        return [], "ERROR cannot read %s: %s" % (path, error)
    return defects, None


def catchers(argv, held, every):
    """The tests of the profile that the words of a defect's `argv` name: a path, `path::case`, or a unittest name
    with dots. A file that is no test, such as a start script, names no suite."""
    found = set()
    for word in argv:
        name = mutate_shared.split_suite(word)[0]
        name = name[2:] if name.startswith("./") else name
        if name not in held:
            dotted = word.split(".")
            modules = ("/".join(dotted[:end]) + ".py" for end in range(len(dotted), 0, -1))
            name = next((module for module in modules if module in held), None)
        if name:
            found.add(name)
    return found & every


def defect_plan(defects, held, every):
    """([(id, file, catching suites)] to ask the picker about, one `stale-case` line per entry that cannot be read)."""
    asked, stale = [], []
    for number, defect in enumerate(defects, 1):
        entry = defect if isinstance(defect, dict) else {}
        label, path, argv = entry.get("id", "entry %d" % number), entry.get("file"), entry.get("argv")
        if not isinstance(path, str) or path not in held:
            stale.append("stale-case: %s: its file cannot be read: %s" % (label, path))
            continue
        words = argv if isinstance(argv, list) and all(isinstance(word, str) for word in argv) else []
        suites = catchers(words, held, every)
        if suites:
            asked.append((label, path, sorted(suites)))
        else:
            stale.append("stale-case: %s: its catcher cannot be read: %s" % (label, argv))
    return asked, stale


def defect_misses(root, parts, asked, is_test, every, selects, said):
    """(`pick-miss` lines, select-failed lines, missing-test lines) of the planted defects of `asked`."""
    misses, failed, missing = [], [], set()
    for label, path, suites in asked:
        every_test = set()
        _, broke, lost = path_tests(root, parts, path, is_test, selects.answer, every_test)
        said |= every_test
        failed += broke
        missing |= lost
        if broke or every_test:  # no answer to judge, or every test
            continue
        named = {path} & every  # a test picks itself
        for part in parts:
            named |= {mutate_shared.split_suite(line)[0] for line in selects.answer(tuple(part["select"]), path)[0]}
        if not named & set(suites):
            misses.append("pick-miss: %s: %s: %s" % (label, path, " ".join(suites)))
    return misses, failed, missing


def stored_runs(root, name):
    """([(file, case)] of the stored red runs of the profile `name` in the checkout at `root`, in file order, and one
    `ERROR` line per file that cannot be read)."""
    folder = os.path.join(root, RED_RUNS)
    if not os.path.isdir(folder):
        return [], []
    found, errors = [], []
    for entry in sorted(os.listdir(folder)):
        if not entry.endswith(".json"):
            continue
        path = os.path.join(folder, entry)
        try:
            with open(path, encoding="utf-8") as handle:
                case = json.load(handle)
            shaped = (isinstance(case["profile"], str) and isinstance(case["run"], int) and isinstance(case["event"], str)
                      and isinstance(case["ran_all"], bool)
                      and all(isinstance(test, str) for test in case["failed"])
                      and all(isinstance(status, str) and isinstance(changed, str) for status, changed in case["changes"]))
        except (OSError, ValueError, KeyError, TypeError) as error:
            errors.append("ERROR %s cannot be read: %r" % (path, error))
            continue
        if not shaped:
            errors.append("ERROR %s cannot be read: a field has the wrong type" % path)
        elif case["profile"] == name:
            found.append((path, case))
    return found, errors


def queue_picks(root, files):
    """(the pick of each stored run file by the checkout's `queue_pick`, the suites that run on every run, those of
    them that a records-only run leaves out)."""
    argv = [sys.executable, "-B", "-c", PICKER, root] + files
    try:
        code, output, hung = _nowindow.run_until_hang(argv, cwd=root, stdin=subprocess.DEVNULL, stderr=subprocess.STDOUT)
        said = output.strip().splitlines()
        if hung or code != 0:
            raise Unread("the picker of %s %s: %s" % (root, "hung" if hung else "exited %d" % code, said[-1] if said else ""))
        answer = json.loads(said[-1])
        picks = [None if pick is None else set(pick) for pick in answer["picks"]]
        return picks, set(answer["always"]), set(answer["free"])
    except (OSError, ValueError, KeyError, TypeError, IndexError) as error:
        raise Unread("the picker of %s gave no answer: %r" % (root, error))


def records_only_test():
    """A test of a changes list: every changed path is one that makes ci-scope.sh leave the record-free suites out."""
    try:
        with open(SCOPE_SCRIPT, encoding="utf-8") as handle:
            text = handle.read()
    except OSError as error:
        raise Unread("the records-only rule cannot be read: %s" % error)
    records, unmapped = RECORD_ARM.search(text), UNMAPPED_ARM.findall(text)
    if not records or not unmapped:
        raise Unread("the records-only rule is not found in %s" % SCOPE_SCRIPT)
    folders = records.group(1).split("|")
    never = {path for arm in unmapped for path in arm.split("|")}

    def records_only(changes):
        # A shell case `*` matches `/`, as fnmatch's does.
        return bool(changes) and all(path not in never and any(fnmatch.fnmatchcase(path, folder) for folder in folders)
                                     for _, path in changes)

    return records_only


def judged_changes(name, case):
    """The changes of a stored run that the pick is judged on: a child profile leaves `.md` out, as `changes` does,
    unless every change is `.md`."""
    if name == OWN_PROFILE:
        return case["changes"]
    return [change for change in case["changes"] if not change[1].endswith(".md")] or case["changes"]


def replay(root, name, parts, is_test, every, selects, said=None):
    """(report lines, exit code, how many runs) of the stored red runs: 1 for a miss or a failed select, else 2 for a
    stale case or an unread run or picker, else 0. A run with a gone changed path is not judged, since its pick is no
    longer the run's. `name` is None for a profile file, which no stored run names, so none is read."""
    if name is None:
        return ["note: stored runs were not replayed, since --profile-file names no profile"], 0, 0
    runs, errors = stored_runs(root, name)

    def exists(path):
        return os.path.isfile(os.path.join(root, path))

    stale, live = [], []
    for path, case in runs:
        changed = judged_changes(name, case)
        gone = [item for status, item in changed if status != "D" and not exists(item)]
        lost = [test for test in case["failed"] if not exists(test)]
        stale += ["stale-case: %d: %s" % (case["run"], item) for item in gone + lost]
        if not gone:
            live.append((path, case, changed, [test for test in case["failed"] if test not in lost]))

    broken, judged = [], []  # judged: (run id, failed tests, the pick with the suites that always run)
    if name == OWN_PROFILE and live:
        try:
            picks, always, free = queue_picks(root, [path for path, _, _, _ in live])
            records_only = records_only_test()
        except Unread as error:
            errors.append("ERROR %s" % error)
        else:
            judged = [(case["run"], failed, None if pick is None else pick | (always - free if records_only(changed) else always))
                      for (_, case, changed, failed), pick in zip(live, picks)]
    else:
        # all asks start before the first answer is read, so they run side by side
        for part in parts:
            selects.ask_all(tuple(part["select"]), [item for _, _, changed, _ in live for _, item in changed])
        for _, case, changed, failed in live:
            chosen = set()
            for _, item in changed:
                tests, broke, _ = path_tests(root, parts, item, is_test, selects.answer, said)
                broken += broke
                chosen = None if tests is None or chosen is None else chosen | (tests & every)
            judged.append((case["run"], failed, chosen))

    misses = ["pick-miss: %d: %s" % (run, test) for run, failed, pick in judged if pick is not None
              for test in failed if test not in pick]
    lines = misses + stale + broken + errors
    return lines, 1 if misses or broken else 2 if stale or errors else 0, len(runs)


def replay_only(args):
    """(report lines, exit code) of the stored runs alone."""
    args.root = mutate_shared._git(args.root, "rev-parse", "--show-toplevel").rstrip("\r\n")
    name, parts = profile_of(args)
    is_test, every = test_reader(args.root, parts)
    with Selects(args.root) as selects:
        lines, code, count = replay(args.root, name, parts, is_test, every, selects)
    return lines + ["replayed: %d" % count], code


def checkout_root(root):
    """The top folder of `root`'s checkout. A checkout that lacks commits of origin's default branch is unread:
    the changes come from that branch, and the files and `select` come from the checkout."""
    top = mutate_shared._git(root, "rev-parse", "--show-toplevel").rstrip("\r\n")
    behind = int(mutate_shared._git(top, "rev-list", "--count", "HEAD..refs/remotes/origin/HEAD", "--"))
    if behind:
        raise Unread("the checkout at %s is stale: %d commit(s) behind origin's default branch" % (top, behind))
    return top


def report(args):
    """(report lines, exit code)."""
    args.root = checkout_root(args.root)
    with Selects(args.root) as selects:
        return judge(args, selects)


def judge(args, selects):
    """`report` with its `select` runs."""
    name, parts = profile_of(args)
    history = changes(args.root, args.count)
    is_test, every = test_reader(args.root, parts)
    picks, failed, failed_paths, missing = {}, [], set(), set()  # picks: path -> its tests, or None when the path runs every test
    missed = set()  # the paths that list a missing test
    # The tests of the parts that the replay runs: the totals of `shared` and `skip-any`. A pick_only suite would grow
    # the total and hide a finding.
    counted = {path for path in every if any(is_test(part, path) for part in parts if not part.get("pick_only"))} or every
    said = set()  # (path, `all:` line) of each path that the picker gave every test
    held = set(mutate_shared._git(args.root, "ls-tree", "-r", "-z", "--name-only", "HEAD").split("\0"))
    also = sorted(set(args.also))
    defects, no_defects = planted_defects(args.root)
    asked, unread = defect_plan(defects, held, every)
    code_paths = code_files(args.root, parts, held, every) if args.every_code_file else []
    # All asks start before the first answer is read, so they run side by side. `selects` runs each path once.
    wanted = ([path for change in history for path in change] + [path for path in also if path in held]
              + [path for _, path, _ in asked] + code_paths)
    for part in parts:
        selects.ask_all(tuple(part["select"]), wanted)
    also_failed = []  # of the paths that no change holds: a failed select of a changed one is in `failed`

    def take(path, broken):
        """Ask `path` once, and keep its pick. `broken` takes its select-failed lines."""
        if path in picks:
            return
        tests, broke, lost = path_tests(args.root, parts, path, is_test, selects.answer, said)
        broken += broke
        if broke:
            failed_paths.add(path)
        missing.update(lost)
        if lost:
            missed.add(path)
        picks[path] = None if tests is None else tests & every

    for number, change in enumerate(history, 1):
        print("change %d of %d" % (number, len(history)), file=sys.stderr, flush=True)
        for path in change:
            take(path, failed)
    for number, path in enumerate(code_paths, 1):
        if not number % 25:
            print("code file %d of %d" % (number, len(code_paths)), file=sys.stderr, flush=True)
        take(path, also_failed)
    out = ["changes: %d" % len(history)]
    if not failed:  # a failed select leaves the score unknown
        skips = sum(1 for change in history
                    if all(picks[path] is not None for path in change)
                    and len(counted & set().union(*(picks[path] for path in change))) < len(counted))
        out.append("skip-any: %d of %d" % (skips, len(history)))
    picks = dict(sorted(picks.items()))
    runs_checks = step_checks(args.root, mutate_shared._git(args.root, "ls-files", "-z").split("\0"))
    checked = {}  # path with no pick -> the shared check that reads it
    for path, chosen in picks.items():
        if chosen is None and path in held and path not in failed_paths | missed:
            for pattern, check in CHECKED_BY:
                if re.fullmatch(pattern, path) and (check not in STEP_CHECKS or check in runs_checks):
                    checked[path] = check
    locks = {part["lockfile"] for part in parts if part.get("lockfile")}
    locks |= {lock[:-len("-lock.json")] + ".json" for lock in locks
              if lock.rsplit("/", 1)[-1] == "package-lock.json"}

    def every_test(path, chosen):
        return path in locks and path in held and chosen is not None and chosen >= counted

    def wide(path, chosen):  # the rule of `shared`
        return (chosen is not None and 2 * len(chosen & counted) > len(counted) and path in held
                and not every_test(path, chosen))

    whole = [path for path, chosen in picks.items() if every_test(path, chosen)]
    out += ["no-rule: %s" % path for path, chosen in picks.items()
            if chosen is None and path in held and path not in failed_paths and path not in checked
            and (path in locks or not needs_no_test(args.root, path))]
    out += ["shared: %s %d/%d" % (path, len(chosen & counted), len(counted)) for path, chosen in picks.items()
            if wide(path, chosen)]
    out += ["checked-by: %s %s" % item for item in checked.items()]
    gone = sum(1 for path in picks if path not in held)
    if gone:
        out.append("gone: %d" % gone)
    out += ["every-test: %s" % path for path in whole]
    for path in also:
        if path not in held:
            out.append("also: %s gone" % path)
            continue
        if path in picks:
            chosen, broke = picks[path], path in failed_paths
        else:
            tests, why, lost = path_tests(args.root, parts, path, is_test, selects.answer, said)
            chosen, broke = None if tests is None else tests & every, bool(why)
            also_failed += why
            missing |= lost
        if not broke:
            out.append("also: %s no rule" % path if chosen is None else "also: %s %d/%d %s" % (
                path, len(chosen & counted), len(counted), "wide" if wide(path, chosen) else "narrow"))
    if name == OWN_PROFILE:
        out += ["whole-tree: %s" % suite for suite in mutate_guard.WHOLE_TREE_SUITES]
    else:
        out.append("whole-tree: none known for this profile")
    if args.every_code_file:
        tests_held = len(every & held)
        out.append("every-code-file: %d asked; not asked: %d tests, %d other paths (data, SQL, templates, the design folder)"
                   % (len(code_paths), tests_held, len(held - {""}) - len(code_paths) - tests_held))
    misses, broke, lost = defect_misses(args.root, parts, asked, is_test, every, selects, said)
    # A file that the history changed too has its failed and missing lines already.
    broke = [line for line in dict.fromkeys(broke) if line not in failed + also_failed]
    out += failed + also_failed + broke + sorted(missing | lost)
    if failed:
        out.append("ERROR %d select run(s) failed, so there is no skip-any score" % len(failed))
    replayed, code, _ = replay(args.root, name, parts, is_test, every, selects, said)
    out += misses + unread + ([no_defects] if no_defects else [])
    out += ["note: %s %s" % item for item in sorted(said)]
    if failed or also_failed or broke or missing or lost or misses:
        code = 1
    elif not code and (unread or (no_defects or "").startswith("ERROR ")):
        code = 2
    return out + replayed, code


def main(argv=None):
    parser = argparse.ArgumentParser(prog="pick_check.py")
    parser.add_argument("--root", required=True, help="the repository to check")
    which = parser.add_mutually_exclusive_group()
    which.add_argument("--profile", choices=sorted(mutate_guard.REPLAY_PROFILES))
    which.add_argument("--profile-file", metavar="JSON")
    parser.add_argument("--count", type=int, default=20, help="how many changes to judge")
    parser.add_argument("--replay-only", action="store_true", help="replay the stored red runs and read no history")
    parser.add_argument("--also", action="append", default=[], metavar="PATH",
                        help="a path to judge as `shared` does, whether or not a change holds it")
    parser.add_argument("--every-code-file", action="store_true",
                        help="also judge each code file that HEAD holds, whether or not a change holds it")
    args = parser.parse_args(argv)
    if args.every_code_file and args.replay_only:
        parser.error("--replay-only asks about no code file")
    if args.also and args.replay_only:
        parser.error("--replay-only picks no --also path")
    if args.count < 1:
        parser.error("--count must be 1 or more")
    args.root = os.path.abspath(args.root)
    try:
        with mutate_guard.stop_on_signals():
            lines, code = replay_only(args) if args.replay_only else report(args)
    except (Unread, OSError, ValueError, re.error) as error:  # a failed git read is a ValueError
        print("ERROR %s" % error)
        return 2
    print("\n".join(lines))
    return code


if __name__ == "__main__":
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    sys.exit(main())
