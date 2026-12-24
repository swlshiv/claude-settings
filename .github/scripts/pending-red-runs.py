#!/usr/bin/env python3
"""Proves each `Red-run: ci-pending: <file> [case]` line of base..HEAD in the `checks` run (decision red-run-trailer-on-test-commits).

    python3 .github/scripts/pending-red-runs.py --base <ref>

For each line that check_red_run.pending_runs keeps, it runs the file at that commit with bin/red-run and wants the class `assert`.
It then runs the same file and words at the commit's parent, and refuses the line when that run is `assert` too: a test that fails
without the new cases proves nothing about them, and the copy holds no git data, so a test that reads the repo through git can fail
there on unchanged code. No other class at the parent refuses, since the commit may add the file or the named class.
When later commits of the range change a path that is no test and no Markdown, the command must also be green with those commits in: a
test that fails because of the copy or the runner is red either way, so it proves nothing.

One line per pending line. Exit 0: every run red (or nothing pending). Exit 1: any other result. Exit 2: the range is unread.
Cost: with nothing pending, the git reads of the range and no test. Else one export and one test run per pending line, one more of
each for the parent when the line's own run is `assert`, and one more of each for the run at HEAD. Stdlib and git only."""
import importlib.util
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "lint"))
sys.path.insert(0, os.path.join(ROOT, "hooks"))
import _nowindow  # noqa: E402  the one home of a no-window child start and of the hang stop (hooks/_nowindow.py)
import check_red_run  # noqa: E402  the one home of which pending lines are left to prove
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


def red_run(rev, command):
    """(class, output) of `command` run in a copy of `rev` by bin/red-run. The class is read from its last line only, since the
    test's own output may hold lines of the same shape; with no such line it is `unread`."""
    sha = check_red_run.git(ROOT, "rev-parse", "--verify", rev + "^{commit}").strip()
    _code, out, _stopped = _nowindow.run_until_hang([sys.executable, os.path.join(ROOT, "bin", "red-run"), sha, "--", *command], cwd=ROOT)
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


def judge(selector, sha, path, words, paths, base, is_test_rel):
    """(True when the line is proven, the text after `<sha> <file>`)."""
    if path not in paths:
        return False, "the commit adds no test line to this file"
    if not check_red_run.case_words_fit(path, words):
        return False, check_red_run.PENDING_NOT_A_CASE
    command, why = selector.linux_command(path)
    if command is None:
        return False, ("local: Linux cannot run this file here (%s). Make the red run on your own computer. A file in the long-file table "
                       "keeps the two-commit form: a later `Red-run: ci <run id> -> <N> failed on <sha>` line" % why)
    run = [*command.split(), path, *words]
    found, out = red_run(sha, run)
    if found != "assert":
        sys.stdout.write(out)
        return False, why_not_red(found)
    before, parent_out = red_run(sha + "^", run)
    if before == "assert":
        sys.stdout.write(parent_out)
        return False, ("local: the run is already red at the parent commit, before these tests, so its red proves nothing. If an "
                       "earlier pending commit's tests cause that red, revert this commit and commit the tests again with the new "
                       "class or case on the ci-pending line. Else " + BY_HAND)
    if product_follows(sha, base, is_test_rel):
        found, out = red_run("HEAD", run)
        if found != "pass":
            sys.stdout.write(out)
            return False, ("not green at HEAD after the product commits (%s), so its red proves nothing. If the file or a named class "
                           "is renamed or gone at HEAD, put the old name back, or replace the branch with one whose test commit carries "
                           "%s from a run on your own computer" % (found, REAL_LINE))
    return True, "assert"


def main(argv):
    if len(argv) != 2 or argv[0] != "--base":
        print("pending-red-runs: usage: pending-red-runs.py --base <ref>")
        return 2
    base = argv[1]
    os.chdir(ROOT)
    try:
        import guard  # is_test_rel is the one home of what a test path is (hooks/guard.py)
        rows = check_red_run.commits(ROOT, base, "HEAD", "", guard.is_test_rel)
        pending = check_red_run.pending_runs(ROOT, rows, check_red_run.listed_long_files(ROOT), base, guard.is_test_rel)
        if not pending:
            print("pending-red-runs: no pending red run in %s..HEAD" % base)
            return 0
        selector = load_selector()
        added = {row[0]: row[4] for row in rows}
        failed = False
        for sha, _subject, path, words in pending:
            proven, text = judge(selector, sha, path, words, added[sha], base, guard.is_test_rel)
            failed = failed or not proven
            print("pending-red-runs: %s%s %s: %s" % ("" if proven else "FAIL: ", sha[:7], " ".join([path, *words]), text), flush=True)
    except (check_red_run.Unknown, OSError, SystemExit) as err:  # the selector exits on a checks.yml or a git read it cannot use
        print("pending-red-runs: UNKNOWN, %s" % err)
        return 2
    return 1 if failed else 0


if __name__ == "__main__":
    utf8_streams.force_utf8_streams(errors="replace")
    sys.exit(main(sys.argv[1:]))
