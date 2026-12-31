#!/usr/bin/env python3
"""Proves each `Red-run: ci-pending: <file> [case]` line of base..HEAD in the `checks` run (decision red-run-trailer-on-test-commits).

    python3 .github/scripts/pending-red-runs.py --base <ref>

For each line that check_red_run.pending_runs keeps, it runs the file at that commit with bin/red-run and wants the class `assert`.
It then runs the same file and words at the commit's parent, and refuses the line when that run is `assert` too: a test that fails
without the new cases proves nothing about them, and the copy holds no git data, so a test that reads the repo through git can fail
there on unchanged code. No other class at the parent refuses, since the commit may add the file or the named class.
Where the runner prints whole case names (failed_cases), a parent run that is `assert` refuses the line only when no case is red now that
was not red there; else the line passes and lists the cases that were red at the parent too.
When later commits of the range change a path that is no test and no Markdown, the command must also be green with those commits in: a
test that fails because of the copy or the runner is red either way, so it proves nothing.

One line per pending line. Exit 0: every run red (or nothing pending). Exit 1: any other result. Exit 2: the range is unread.
Cost: with nothing pending, the git reads of the range and no test. Else one export and one test run for each distinct pair of commit
and command: a line's commit, its parent, and HEAD when product commits follow. They run side by side, at most
mutate_shared.job_count() at once. All of a line's runs start, also when its first one refuses it. Stdlib and git only."""
import importlib.util
import os
import re
import signal
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "lint"))
sys.path.insert(0, os.path.join(ROOT, "hooks"))
import _nowindow  # noqa: E402  the one home of a no-window child start and of the hang stop (hooks/_nowindow.py)
import check_red_run  # noqa: E402  the one home of which pending lines are left to prove
import mutate_shared  # noqa: E402  the one home of how many suites run at once (hooks/mutate_shared.py)
import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)

SELECTOR = os.path.join(ROOT, ".github", "scripts", "touched-tests.py")  # its linux_command says what Linux can run


REAL_LINE = "`Red-run: <command> -> <N> failed on <sha>`"
# Not through red-run on the lane's own computer either: every red-run copy lacks git data.
BY_HAND = ("make the red run on your own computer, in your own checkout at that commit and not through `red-run`, whose copy has no "
           "git data. A busy Mac's queue does not refuse a Python run that names the new class or case. Then revert the commit and "
           "commit the tests again with " + REAL_LINE)


def load_selector():
    spec = importlib.util.spec_from_file_location("touched_tests", SELECTOR)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# A unittest block header, which a rule of `=` opens, so a line an assertion message quotes is no header.
UNITTEST_HEADER = re.compile(r"^={60,}\r?\n(FAIL|ERROR): (\S+) \(([\w.]+)\)", re.M)
UNITTEST_RAN = re.compile(r"^Ran \d+ tests? in ", re.M)
PRINTED_CASE = re.compile(r"^FAIL (\S.*?)[ \t\r]*$", re.M)  # the line of a suite with its own runner (hooks/case_runner_test.py)
# That runner's summary line. Only under it is a `FAIL` line the whole case name: other runners add a detail there that can differ by run.
RUNNER_SUMMARY = re.compile(r"^\d+ cases, \d+ failed, \d+ skipped[ \t\r]*$", re.M)


def failed_cases(out, errors=False):
    """The names of the cases `out` reports as failed, empty when it names none. A unittest case is `Class.method` (with `errors`,
    one that raised counts too), and unittest output is read by its headers only. Other output is read by its `FAIL <name>` lines,
    and only when it holds the case runner's summary line."""
    heads = UNITTEST_HEADER.findall(out)
    if not (heads or UNITTEST_RAN.search(out)):
        return set(PRINTED_CASE.findall(out)) if RUNNER_SUMMARY.search(out) else set()
    names = set()
    for word, method, where in heads:
        if word == "FAIL" or errors:
            parts = where.split(".")
            if parts[-1] == method:  # newer Pythons end the dotted name with the method
                parts.pop()
            names.add("%s.%s" % (parts[-1], method))
    return names


OUTPUT = threading.Lock()
WORKER = "pending-run"  # the name prefix of each worker thread


def emit(text):
    """Every write to stdout: one write under one lock that ends in a newline, so no run's line joins another's."""
    with OUTPUT:
        sys.stdout.write(text if text.endswith("\n") else text + "\n")
        sys.stdout.flush()


def red_run(sha, command, path, label):
    """(class, output) of `command` run in a copy of the commit `sha` by bin/red-run, with a `run start:` and a `run end:` line
    that name `label`. The class is read from the output's last line only, since the test's own output may hold lines of the same
    shape; with no such line it is `unread`."""
    emit("run start: %s: %s %s" % (label, sha[:7], path))
    began = time.monotonic()
    _code, out, _stopped = _nowindow.run_until_hang([sys.executable, os.path.join(ROOT, "bin", "red-run"), sha, "--", *command], cwd=ROOT)
    emit("run end: %s: %.0f s" % (label, time.monotonic() - began))
    lines = out.rstrip().splitlines()
    head = "red-run %s: " % sha[:7]
    return (lines[-1][len(head):] if lines and lines[-1].startswith(head) else "unread"), out


def product_follows(sha, base, is_test_rel):
    """True when a non-merge commit of the range after `sha` changes a path that is no test and no Markdown. Commits are read, not
    the two trees: on a pull request HEAD is the merge with the base branch, whose own changes are not the lane's."""
    paths = check_red_run.git(ROOT, "log", "--no-merges", "--no-renames", "--name-only", "-z", "--format=", sha + "..HEAD", "^" + base).split("\0")
    return any(path and not is_test_rel(path) and not path.lower().endswith(".md") for path in (entry.strip("\n") for entry in paths))


def why_not_red(found):
    return {"pass": "not red: the run passed",
            "crash": ("crash: the run failed with no failed assertion. Fix the test if it is broken. A test that reads the repo "
                      "through git can also crash in this copy only: " + BY_HAND),
            "timeout": "not red: the hang stop ended the run"}.get(found, "not red: the run ended as %s" % found)


def command_of(selector, path, words, paths):
    """(command, None) for a line that can be run, else (None, the refusal that needs no run)."""
    if path not in paths:
        return None, "the commit adds no test line to this file"
    if not check_red_run.case_words_fit(path, words):
        return None, check_red_run.PENDING_NOT_A_CASE
    command, why = selector.linux_command(path)
    if command is None:
        return None, ("local: Linux cannot run this file here (%s). Make the red run on your own computer. A file in the long-file table "
                      "keeps the two-commit form: a later `Red-run: ci <run id> -> <N> failed on <sha>` line" % why)
    return [*command.split(), path, *words], None


def judge(refusal, runs):
    """(True when the line is proven, the text after `<sha> <file>`). `runs` are the futures of the line's runs: the test commit,
    its parent, and HEAD when product commits follow."""
    if refusal:
        return False, refusal
    found, out = runs[0].result()
    if found != "assert":
        emit(out)
        return False, why_not_red(found)
    before, parent_out = runs[1].result()
    listed = ""
    if before == "assert":
        now, then = failed_cases(out), failed_cases(parent_out, errors=True)
        if not (then and now - then):
            emit(parent_out)
            return False, ("local: the run is already red at the parent commit, before these tests, so its red proves nothing. If an "
                           "earlier pending commit's tests cause that red, revert this commit and commit the tests again with the new "
                           "class or case on the ci-pending line. Else " + BY_HAND)
        if now & then:
            listed = "; red at the parent too, so no proof: " + ", ".join(sorted(now & then))
    if len(runs) > 2:
        found, out = runs[2].result()
        if found != "pass":
            emit(out)
            return False, ("not green at HEAD after the product commits (%s), so its red proves nothing. If the file or a named class "
                           "is renamed or gone at HEAD, put the old name back, or replace the branch with one whose test commit carries "
                           "%s from a run on your own computer" % (found, REAL_LINE))
    return True, "assert" + listed


def plan(selector, pending, rows, base, is_test_rel):
    """(lines, runs). `lines` holds (sha, file and words, refusal, run keys) in the order of `pending`. `runs` maps each distinct
    (full sha, command) to (file, the labels of the lines that read it), so an equal pair runs once."""
    head = check_red_run.git(ROOT, "rev-parse", "--verify", "HEAD^{commit}").strip()
    parents = {row[0]: row[1] for row in rows}
    added = {row[0]: row[4] for row in rows}
    lines, runs = [], {}
    for number, (sha, _subject, path, words) in enumerate(pending, 1):
        command, refusal = command_of(selector, path, words, added[sha])
        keys = []
        if command:
            if parents[sha] is None:
                raise check_red_run.Unknown("%s has no parent commit" % sha[:7])
            wanted = [(sha, "the test commit"), (parents[sha], "its parent")]
            if product_follows(sha, base, is_test_rel):
                wanted.append((head, "HEAD"))
            for at, (rev, name) in enumerate(wanted, 1):
                key = (rev, tuple(command))
                keys.append(key)
                label = "line %d of %d, run %d of %d, %s" % (number, len(pending), at, len(wanted), name)
                runs.setdefault(key, (path, []))[1].append(label)
        lines.append((sha, " ".join([path, *words]), refusal, keys))
    return lines, runs


def stop_runs():
    """TERM to every process below this one. Each bin/red-run then removes its own copy."""
    for pid in _nowindow.descendants(os.getpid()):
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            pass  # it ended since the read


def prove(lines, runs):
    """Run `runs` side by side and print each line's verdict in line order. True when a line is not proven."""
    pool = ThreadPoolExecutor(mutate_shared.job_count(), thread_name_prefix=WORKER)
    failed = False
    try:
        futures = {key: pool.submit(red_run, key[0], key[1], path, "; ".join(labels)) for key, (path, labels) in runs.items()}
        for sha, named, refusal, keys in lines:
            proven, text = judge(refusal, [futures[key] for key in keys])
            failed = failed or not proven
            emit("pending-red-runs: %s%s %s: %s" % ("" if proven else "FAIL: ", sha[:7], named, text))
    except BaseException:
        # Cancel first: a worker that the TERM frees would else take a queued run, which gets no TERM.
        pool.shutdown(wait=False, cancel_futures=True)
        # A pass misses a run whose process has not started yet, so pass again until every worker has ended. The threads are read by
        # name: a TERM inside `submit` leaves a started worker that the pool has not recorded, so its shutdown would not wait for it.
        while any(thread.name.startswith(WORKER) for thread in threading.enumerate()):
            stop_runs()
            time.sleep(0.2)  # time-pinned-ok: how often the TERM pass repeats; it is no time limit on a run
        raise
    finally:
        pool.shutdown()
    return failed


def main(argv):
    if len(argv) != 2 or argv[0] != "--base":
        emit("pending-red-runs: usage: pending-red-runs.py --base <ref>")
        return 2
    base = argv[1]
    os.chdir(ROOT)
    try:
        import guard  # is_test_rel is the one home of what a test path is (hooks/guard.py)
        rows = check_red_run.commits(ROOT, base, "HEAD", "", guard.is_test_rel)
        pending = check_red_run.pending_runs(ROOT, rows, check_red_run.listed_long_files(ROOT), base, guard.is_test_rel)
        if not pending:
            emit("pending-red-runs: no pending red run in %s..HEAD" % base)
            return 0
        failed = prove(*plan(load_selector(), pending, rows, base, guard.is_test_rel))
    except (check_red_run.Unknown, OSError, SystemExit) as err:  # the selector exits on a checks.yml or a git read it cannot use
        emit("pending-red-runs: UNKNOWN, %s" % err)
        return 2
    return 1 if failed else 0


if __name__ == "__main__":
    utf8_streams.force_utf8_streams(errors="replace")
    _nowindow.end_on_signals()  # TERM ends as SystemExit, so the runs below are stopped and the exit is UNKNOWN
    sys.exit(main(sys.argv[1:]))
