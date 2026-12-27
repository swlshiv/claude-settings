#!/usr/bin/env python3
"""Names each file a pull request adds that the child's test picker has no test for (decision child-cites-not-copies).

    python3 lint/added_files.py <child root>    # env BASE_SHA: the pull request's base; the body is read as `aligned` reads it

The judge is the report of skills/ci-hygiene/pick_check.py, the one home of the `test-pick` row. It reads the newest
change of origin's default branch, so it runs on a throwaway clone whose origin/HEAD is one commit that adds exactly
the pull request's added files. The row's own exemptions then apply, the child's checkout keeps its refs, and a
checkout with no origin/HEAD, or behind it, is judged too.

It warns while `REFUSES` is false. Exit 1 only for a gap when it is true. A repo with no origin or no picker profile, and a picker that cannot run, exit 0.
"""
import argparse
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
HOME = os.path.dirname(HERE)
PICK_FOLDER = os.path.join(HOME, "skills", "ci-hygiene")
sys.path[:0] = [PICK_FOLDER, os.path.join(HOME, "hooks")]
import _nowindow  # noqa: E402
import _test_temp  # noqa: E402  rmtree_quiet clears read-only git objects
import mutate_shared  # noqa: E402
try:
    import pick_check  # noqa: E402  the one home of which file needs a test
    import mutate_guard  # noqa: E402  stop_on_signals; pick_check imports it too, so it costs nothing more
    ABSENT = None
except ImportError as error:  # a copied install may hold hooks and lint alone
    pick_check, ABSENT = None, str(error)

REFUSES = False  # true only after real lanes in two child repos show no false alarm
EXCUSE = re.compile(r"^No test of its own: (.+?) -- (.*[^.\u2026\s].*)$")  # a reason of dots alone is no reason
NO_PROFILE = "no profile named "  # how pick_check.profile_of says that the repo has no picker
git = mutate_shared._git


def added_paths(root, base):
    """The files that HEAD adds past its merge base with `base`. A rename is no add."""
    start = git(root, "merge-base", base, "HEAD").strip()
    names = git(root, "diff", "--name-only", "-z", "--diff-filter=A", "-M", "-l0", start, "HEAD", "--")
    return [name for name in names.split("\0") if name]


def add_only_clone(root, clone, added):
    """Make `clone` a checkout of HEAD whose origin/HEAD is one commit that adds `added` to the rest of HEAD's tree."""
    head = git(root, "rev-parse", "HEAD").strip()
    url = git(root, "remote", "get-url", "origin").strip()
    git(root, "clone", "--quiet", "--shared", "--no-checkout", "--", root, clone)
    git(clone, "remote", "set-url", "origin", url)  # pick_check takes its profile from this URL
    who = ["-c", "user.name=added-files", "-c", "user.email=added-files@localhost", "commit-tree"]
    git(clone, "read-tree", head)
    git(clone, "update-index", "--force-remove", "-z", "--stdin", stdin="".join(p + "\0" for p in added).encode("utf-8"))
    before = git(clone, *who, "-m", "before", git(clone, "write-tree").strip()).strip()
    after = git(clone, *who, "-m", "added", "-p", before, head + "^{tree}").strip()
    git(clone, "update-ref", "--no-deref", "refs/remotes/origin/HEAD", after)
    git(clone, "-c", "core.hooksPath=" + os.devnull, "checkout", "--quiet", "--force", "--detach", after)


def judge(root, added):
    """({added path: what the picker said}, why some added file was not judged or None); None for both when the
    `test-pick` row reads none of `added`."""
    temp = tempfile.mkdtemp(prefix="added-files-")
    try:
        clone = os.path.join(temp, "clone")
        add_only_clone(root, clone, added)
        # The row's own read of the history. A change with no file it judges makes it take the commit before.
        if not set(pick_check.changes(clone, 1)[0]) <= set(added):
            return None, None
        code, output, hung = _nowindow.run_until_hang(
            [sys.executable, os.path.join(PICK_FOLDER, "pick_check.py"), "--root", clone, "--count", "1"],
            stdin=subprocess.DEVNULL)
    finally:
        _test_temp.rmtree_quiet(temp)
    # The report is one item per line, so a name that holds a line end is put back on one line before the read.
    shown = {path: path.replace("\r", "\\r").replace("\n", "\\n") for path in added}
    for path in sorted(added, key=len, reverse=True):
        output = output.replace(path, shown[path]) if shown[path] != path else output
    report = [line.partition(": ")[::2] for line in output.splitlines()]
    if hung or not any(kind == "changes" for kind, _ in report):
        errors = [line for line in output.splitlines() if line.startswith("ERROR ")]
        return {}, "pick_check.py %s" % ("hung" if hung else "exited %d: %s" % (code, errors[0] if errors else "no report"))
    gaps, broken = {}, None
    for path in added:
        name = shown[path]
        missing = [rest[len(name) + 2:] for kind, rest in report if kind == "missing-test" and rest.startswith(name + ": ")]
        failed = [rest for kind, rest in report if kind == "select-failed" and rest.startswith(name + " ")]
        if missing:
            gaps[path] = "missing test " + ", ".join(missing)
        elif failed:
            broken = broken or "the picker failed on " + failed[0]
        elif ("no-rule", name) in report:
            gaps[path] = "no rule"
    return gaps, broken


def said(text):
    """`text` as one line of a workflow command."""
    return text.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def warn(text):
    print("::warning::added-files: " + said(text))


def excused():
    """{path: reason} of the pull request body's `No test of its own:` lines outside a code fence or an HTML comment."""
    from check_skill_model_rows import live_lines  # the one read of what markdown hides; lazy, as is pr_body
    from compliance_probes import pr_body  # the one read of the body; lazy, since only a gap needs it
    found = (EXCUSE.match(line.strip()) for line in live_lines(pr_body() or ""))
    return {m.group(1): m.group(2) for m in found if m}


def main(argv=None):
    parser = argparse.ArgumentParser(prog="added_files.py")
    parser.add_argument("root", help="the checkout of the pull request")
    args = parser.parse_args(argv)
    try:
        root = git(os.path.abspath(args.root), "rev-parse", "--show-toplevel").rstrip("\r\n")
        base = os.environ.get("BASE_SHA", "").strip()
        if not base:
            raise ValueError("BASE_SHA, the base of the pull request, is not set")
        added = added_paths(root, base)
        if not added:
            print("added-files: the pull request adds no file")
            return 0
        try:
            git(root, "remote", "get-url", "origin")
        except ValueError:  # pick_check names a profile by the origin, so this repository has no picker
            print("added-files: n/a, this repository has no origin remote, so no picker profile")
            return 0
        if ABSENT:
            warn("not judged: %s" % ABSENT)
            return 0
        try:
            pick_check.profile_of(argparse.Namespace(root=root, profile=None, profile_file=None))
        except pick_check.Unread as error:
            if not str(error).startswith(NO_PROFILE):
                raise
            print("added-files: n/a, pick_check has no picker profile for this repository")
            return 0
        with mutate_guard.stop_on_signals():  # a stopped run still removes its clone
            gaps, broken = judge(root, added)
    except ((pick_check.Unread,) if pick_check else ()) + (OSError, ValueError) as error:
        warn("not judged: %s" % error)
        return 0
    if gaps is None:
        print("added-files: the pull request adds no file that the test-pick row judges")
        return 0
    if broken:
        warn("not judged: %s" % broken)
    reasons = excused() if gaps else {}
    for path in [path for path in gaps if path in reasons]:
        print("added-files: %s passes by the pull request's line: %s" % (said(path), said(reasons[path])))
        del gaps[path]
    for path, what in gaps.items():
        warn("%s: %s. Give the path a rule in the repository's picker, or a test. For a false alarm, add this line to "
             "the pull request's text: No test of its own: %s -- <reason>" % (path, what, path))
    if not gaps and not broken:
        print("added-files: %d added file(s), no gap" % len(added))
    return 1 if gaps and REFUSES else 0


if __name__ == "__main__":
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch
    utf8_streams.force_utf8_streams()
    sys.exit(main())
