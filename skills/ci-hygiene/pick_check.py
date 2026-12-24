#!/usr/bin/env python3
"""Check how well a repository picks the tests of a change (skill ci-hygiene). Standard library only.

    python3 skills/ci-hygiene/pick_check.py --root <repo> [--profile NAME | --profile-file JSON] [--count 20]

It reads the newest `--count` changes of origin's default branch and runs the profile's `select` once per
changed file that is not `.md`, several runs at once. The profile is a replay profile of hooks/mutate_guard.py.
It writes no file. Run it on a checkout that holds origin's default branch. Progress goes to stderr.
A config path of `CHECKED_BY` that picks no test is `checked-by`, not `no-rule`, when the checkout runs that
check. A changed path that HEAD does not hold is no `no-rule`: `gone` counts them. A profile's lockfile, or
the package.json beside a package-lock.json, that picks every test is `every-test`, not `shared`.
Exit 0: a complete report. Exit 1: a select failed or a listed test is missing. Exit 2: the report could not
be read. A non-zero exit is never a pass. A `missing-test` line is a real finding. Any other non-zero exit
is unknown.
"""
import argparse
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

sys.dont_write_bytecode = True  # the check writes no file
# The skill folder is a link into the checkout, so the hooks and lint sit beside its real path.
CHECKOUT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
sys.path[:0] = [os.path.join(CHECKOUT, "hooks"), os.path.join(CHECKOUT, "lint")]
import _nowindow  # noqa: E402
from all_jobs_passed_rules import steps_part, yaml_scalar  # noqa: E402
from guard_core import basename, resolve_command, segment_tokens, split_segments, strip_heredoc_bodies, strip_redirections  # noqa: E402
from workflow_steps import job_block, job_names, run_body, step_blocks, step_key  # noqa: E402
import mutate_guard  # noqa: E402  the home of REPLAY_PROFILES and WHOLE_TREE_SUITES
import mutate_shared  # noqa: E402

BATCH_MERGE = re.compile(r"^Merge pull request #\d+ from [^/\s]+/batch-")
OWN_PROFILE = "claude_settings"  # the one profile whose repository has a WHOLE_TREE_SUITES list
MOST_SELECTS = 8  # the most selects at once: each is a process of its own, on a computer other sessions share


# Every `kind: ...` line a report prints. lint/compliance_probes.py reads a line of any other kind as unknown.
LINE_KINDS = ("changes", "skip-any", "no-rule", "shared", "checked-by", "gone", "every-test", "whole-tree",
              "select-failed", "missing-test")
WORKFLOW_PATH = r"\.github/workflows/[^/]+\.ya?ml"
# The config paths that a shared check reads: (path pattern, the check).
CHECKED_BY = (
    (WORKFLOW_PATH, "zizmor"),
    (r"\.github/dependabot\.yml", "zizmor"),
    (r"\.code-check\.json", "code-check"),
    (r"\.claude/layout-extras\.json", "layout probe"),
    (r"\.github/stamp\.json", "ci probe and merge tool"),
)
# The checks of CHECKED_BY that run only where a workflow step runs them: check -> the `uses:` values that do.
STEP_CHECKS = {"zizmor": r"(^|/)actions/zizmor(@|$)|^zizmorcore/zizmor-action@",
               "code-check": r"(^|/)actions/code-check(@|$)"}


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


def select(root, command, path):
    """(the lines `command` prints for `path`, None), or (None, why it failed)."""
    argv = [part.replace("{path}", path) for part in command]
    try:
        code, output, hung = _nowindow.run_until_hang(argv, cwd=root, stdin=subprocess.DEVNULL)
    except OSError as error:
        return None, "did not run (%s): %s" % (error, " ".join(argv))
    if hung or code != 0:
        return None, "%s: %s" % ("hung" if hung else "exited %d" % code, " ".join(argv))
    return [line.strip() for line in output.splitlines() if line.strip()], None


def runs_zizmor(script):
    """True when a command of the shell text `script` is zizmor, by name or through `pipx run` or `uvx`."""
    for segment in split_segments(strip_heredoc_bodies(script)):
        words = segment_tokens(strip_redirections(segment)) or []
        start = resolve_command(words)
        if start is None:
            continue
        command, rest = basename(words[start]), words[start + 1:]
        if command == "pipx" and rest[:1] == ["run"]:
            command, rest = "uvx", rest[1:]
        if command == "uvx":
            command = next((word for word in rest if not word.startswith("-")), "")
        if re.split(r"[@=]", command)[0] == "zizmor":
            return True
    return False


def step_checks(root, tracked):
    """The checks of STEP_CHECKS that a step of a tracked workflow runs. A workflow that cannot be read runs none."""
    found = set()
    for path in tracked:
        if not re.fullmatch(WORKFLOW_PATH, path):
            continue
        try:
            with open(os.path.join(root, path), encoding="utf-8") as handle:
                text = handle.read()
        except (OSError, UnicodeError):
            continue
        for job in job_names(text):
            for step in step_blocks(steps_part(job_block(text, job))):
                uses, run = yaml_scalar(step_key(step, "uses") or ""), run_body(step) or ""
                found.update(check for check, pattern in STEP_CHECKS.items() if re.search(pattern, uses))
                if run == step_key(step, "run"):  # a one-line value: drop its quotes and YAML comment
                    run = yaml_scalar(run)
                if runs_zizmor(run):
                    found.add("zizmor")
    return found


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
    name, parts = profile_of(args)
    history = changes(args.root, args.count)
    tracked = mutate_shared._git(args.root, "ls-files", "-z").split("\0")
    known = set(tracked)

    def is_test(part, path):
        """`path` matches the part's `tests`, and its `suite_filter` does not drop it. A deleted path has no text to read."""
        if not re.search(part["tests"], path):
            return False
        try:
            return path not in known or mutate_shared._is_suite(args.root, "HEAD", part, path)
        except (KeyError, TypeError) as error:  # `_is_suite` reads the filter's keys, value types and `keep` name
            raise Unread("the profile is malformed: its suite_filter has a missing key, a wrong type or an unknown filter: %s"
                         % error)

    every = {path for path in tracked if any(is_test(part, path) for part in parts)}
    if not every:
        raise Unread("no tracked file matches the profile's `tests`")
    picks, failed, failed_paths, missing = {}, [], set(), set()  # picks: path -> its tests, or None when the path runs every test
    missed = set()  # the paths that list a missing test
    runs = dict.fromkeys((tuple(part["select"]), path) for change in history for path in change for part in parts)
    pool = ThreadPoolExecutor(min(mutate_shared.job_count(), MOST_SELECTS))
    try:
        selected = {run: pool.submit(select, args.root, *run) for run in runs}
        for number, change in enumerate(history, 1):
            print("change %d of %d" % (number, len(history)), file=sys.stderr, flush=True)
            for path in change:
                if path in picks:
                    continue
                answers = {}  # parts that share one select command share its one run
                chosen, covered, broken = set(), False, False
                for part in parts:
                    command = tuple(part["select"])
                    if command not in answers:
                        answers[command] = selected[command, path].result()
                        if answers[command][1]:
                            failed.append("select-failed: %s %s" % (path, answers[command][1]))
                            failed_paths.add(path)
                    lines, why = answers[command]
                    if why:
                        broken = True
                        continue
                    for line in lines:
                        suite = mutate_shared.split_suite(line)[0]
                        if not re.search(part["tests"], suite):
                            continue
                        if not os.path.isfile(os.path.join(args.root, suite)):
                            missing.add("missing-test: %s: %s" % (path, line))
                            missed.add(path)
                        elif is_test(part, suite):
                            chosen.add(suite)
                            covered = True
                if any(is_test(part, path) for part in parts):
                    chosen.add(path)
                    covered = True
                picks[path] = chosen & every if covered and not broken else None
    finally:
        pool.shutdown(cancel_futures=True)  # a failed read or Ctrl-C starts no queued select
    out = ["changes: %d" % len(history)]
    if not failed:  # a failed select leaves the score unknown
        skips = sum(1 for change in history
                    if all(picks[path] is not None for path in change)
                    and len(set().union(*(picks[path] for path in change))) < len(every))
        out.append("skip-any: %d of %d" % (skips, len(history)))
    picks = dict(sorted(picks.items()))
    held = set(mutate_shared._git(args.root, "ls-tree", "-r", "-z", "--name-only", "HEAD").split("\0"))
    runs_checks = step_checks(args.root, tracked)
    checked = {}  # path with no pick -> the shared check that reads it
    for path, chosen in picks.items():
        if chosen is None and path in held and path not in failed_paths | missed:
            for pattern, check in CHECKED_BY:
                if re.fullmatch(pattern, path) and (check not in STEP_CHECKS or check in runs_checks):
                    checked[path] = check
    locks = {part["lockfile"] for part in parts if part.get("lockfile")}
    locks |= {lock[:-len("-lock.json")] + ".json" for lock in locks
              if lock.rsplit("/", 1)[-1] == "package-lock.json"}
    whole = [path for path, chosen in picks.items() if path in locks and chosen == every]
    out += ["no-rule: %s" % path for path, chosen in picks.items()
            if chosen is None and path in held and path not in failed_paths and path not in checked]
    out += ["shared: %s %d/%d" % (path, len(chosen), len(every)) for path, chosen in picks.items()
            if chosen is not None and 2 * len(chosen) > len(every) and path not in whole]
    out += ["checked-by: %s %s" % item for item in checked.items()]
    gone = sum(1 for path in picks if path not in held)
    if gone:
        out.append("gone: %d" % gone)
    out += ["every-test: %s" % path for path in whole]
    if name == OWN_PROFILE:
        out += ["whole-tree: %s" % suite for suite in mutate_guard.WHOLE_TREE_SUITES]
    else:
        out.append("whole-tree: none known for this profile")
    out += failed + sorted(missing)
    if failed:
        out.append("ERROR %d select run(s) failed, so there is no skip-any score" % len(failed))
    return out, 1 if failed or missing else 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog="pick_check.py")
    parser.add_argument("--root", required=True, help="the repository to check")
    which = parser.add_mutually_exclusive_group()
    which.add_argument("--profile", choices=sorted(mutate_guard.REPLAY_PROFILES))
    which.add_argument("--profile-file", metavar="JSON")
    parser.add_argument("--count", type=int, default=20, help="how many changes to judge")
    args = parser.parse_args(argv)
    if args.count < 1:
        parser.error("--count must be 1 or more")
    args.root = os.path.abspath(args.root)
    try:
        lines, code = report(args)
    except (Unread, OSError, ValueError, re.error) as error:  # a failed git read is a ValueError
        print("ERROR %s" % error)
        return 2
    print("\n".join(lines))
    return code


if __name__ == "__main__":
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    sys.exit(main())
