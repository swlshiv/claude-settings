"""Runs the test files a pull request edits, in the caller's merge checkout (the working folder).
`python3 touched_tests.py --profile NAME [--shard=<i>/<n>] [--seconds=<file>]`. Exit 0 green, 1 red.

The change is HEAD^1..HEAD. NAME is a profile of `REPLAY_PROFILES` (hooks/mutate_guard.py), which says which files
are tests, what installs their packages and what runs one. Only the edited ones run: a green run proves no other test.

With a shard, the run takes part i of n of the edited test files; the n parts together hold each file once. `--seconds`
names a JSON object {path: seconds} in the checkout that balances them."""
import argparse
import contextlib
import json
import os
import re
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "hooks"))
import mutate_guard  # noqa: E402  the profiles
import mutate_shared  # noqa: E402  the pick, the install, the links and the hang stop
from shard_balance import balanced  # noqa: E402  the one split by seconds
from tree_export import unlink_dir  # noqa: E402
from utf8_streams import force_utf8_streams  # noqa: E402


def say(text: str, summary: bool = False) -> None:
    """Print a line, flushed. With `summary`, put it in the job summary too."""
    print(text, flush=True)
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary and path:
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(text + "\n")


def batch_prefix() -> str:
    """The head ref prefix of a batch, from its home. merge.py is slow to load, so only a run with a head ref does."""
    sys.path.insert(0, os.path.join(HERE, "..", "..", "merge"))
    import merge
    return merge.BATCH_PREFIX


def read_shard(value: str):
    """(i, n) of a `<i>/<n>` value with 1 <= i <= n, else None."""
    match = re.fullmatch(r"([1-9][0-9]*)/([1-9][0-9]*)", value)
    if not match or int(match.group(1)) > int(match.group(2)):
        return None
    return int(match.group(1)), int(match.group(2))


def read_seconds(path: str) -> dict:
    """{path: seconds} of the JSON file `path`. OSError or ValueError when it cannot be read as positive numbers by path."""
    with open(path, encoding="utf-8-sig") as handle:
        table = json.load(handle)
    if not isinstance(table, dict):
        raise ValueError("not a JSON object")
    for name, value in table.items():
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 < value < float("inf"):
            raise ValueError("%s has the seconds %r" % (name, value))
    return table


def shard_of(picked: list, shard: tuple, seconds: dict) -> list:
    """The entries of `picked` (picked_suites) that shard (i, n) runs, in their order. A file with no seconds counts as the mean of
    those listed. With none listed, the shards differ by one file at most."""
    unlisted = sum(seconds.values()) / len(seconds) if seconds else 1
    shards = balanced({(suite, index): seconds.get(suite, unlisted) for index, suite in picked}, shard[1])
    mine = set(shards[shard[0] - 1]) if shard[0] <= len(shards) else set()
    return [(index, suite) for index, suite in picked if (suite, index) in mine]


def real_folders():
    """A `place` for install() that copies each install into the checkout as a real folder: a test that reads its packages through a
    link can fail on the link. Only for a checkout the caller throws away."""
    placed = set()

    def place(root: str, folder, part: dict) -> None:
        name = part.get("link", "node_modules")
        if not folder or not name:
            return
        source = os.path.join(folder, name)
        target = os.path.join(root, os.path.dirname(part.get("lockfile", "package-lock.json")), name)
        if target in placed or not os.path.isdir(source):
            return
        if os.path.lexists(target):
            raise OSError("%s exists, so no install can go there" % target)
        shutil.copytree(source, target, symlinks=True)
        placed.add(target)

    return place


def install(root: str, parts: list, deps: str, place=None):
    """Install and link the packages of every part, because a test of one part may import another's.
    Return (each part's install folder, why one failed)."""
    folders = []
    for part in parts:
        folder, why = mutate_shared._ensure_deps(root, "HEAD", part, deps)
        if not why:
            try:
                (place or mutate_shared._link_deps)(root, folder, part)
            except OSError as error:
                why = str(error)
        if why:
            return folders, why
        folders.append(folder)
    return folders, ""


def picked_suites(root: str, profile: dict, files: dict):
    """(the profile's parts, [(part index, suite)] of the test files among `files`, {path: status}, that HEAD holds).
    A `pick_only` part is left out: its suites cannot run here."""
    parts = list(profile["parts"].values()) if "parts" in profile else [profile]
    parts = [part for part in parts if not part.get("pick_only")]
    return parts, [(index, suite) for index, part in enumerate(parts)
                   for suite in mutate_shared.edited_suites(root, "HEAD", part, files)]


@contextlib.contextmanager
def installed(root: str, parts: list, place=None):
    """install() of every part in a temporary folder, removed on the way out: yields (each part's install folder, why one failed)."""
    deps = tempfile.mkdtemp(prefix="touched_tests_")
    try:
        with mutate_guard.stop_on_signals():
            yield install(root, parts, deps, place)
    finally:
        # Each link goes first, as a link: a recursive delete that met one would empty the install it points at.
        if all([unlink_dir(link) for link in mutate_shared._LINKS.pop(root, [])]):
            shutil.rmtree(deps, ignore_errors=True)


def execute(root: str, part: dict, suite: str, folder):
    """Run one test file under the hang stop: (exit code, its output, True when it was stopped). OSError when it cannot start."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GITHUB_")}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    # action.yml passes its own inputs in these; a caller's test must not read them.
    env.pop("TOUCHED_SHARD", None)
    env.pop("TOUCHED_SECONDS", None)
    return mutate_shared.run_in_group(mutate_shared.suite_command(part, suite, folder),
                                      os.path.join(root, part.get("cwd", "")), env=env)


def run(root: str, part: dict, suite: str, folder) -> bool:
    """Run one test file, print all it printed (a skip of its own included) and say whether it passed."""
    try:
        code, output, stopped = execute(root, part, suite, folder)
    except OSError as error:
        code, output, stopped = 1, "did not run: %s" % error, False
    if output:
        print(output, end="" if output.endswith("\n") else "\n")
    if stopped:
        print("stopped on a hang: %s" % suite)
    passed = code == 0 and not stopped
    say("%s %s" % ("PASS" if passed else "FAIL", suite))
    return passed


def main(argv=None, profiles=None) -> int:
    parser = argparse.ArgumentParser(description="Run the test files a pull request edits.")
    parser.add_argument("--profile", required=True)
    parser.add_argument("--shard", default="")
    parser.add_argument("--seconds", default="")
    args = parser.parse_args(argv)
    name = args.profile
    profiles = mutate_guard.REPLAY_PROFILES if profiles is None else profiles
    force_utf8_streams("replace")
    if name not in profiles:
        say("unknown profile %r; known: %s" % (name, ", ".join(sorted(profiles))))
        return 1
    shard = read_shard(args.shard) if args.shard else None
    if args.shard and not shard:
        say("shard %r: want <i>/<n> with 1 <= i <= n. Nothing ran." % args.shard)
        return 1
    root = os.getcwd()
    try:
        seconds = read_seconds(args.seconds) if args.seconds else {}
    except (OSError, ValueError) as error:
        say("cannot read the seconds file %s, so no test ran: %s" % (args.seconds, error))
        return 1
    try:
        # A depth-1 clone holds no parent commit, though HEAD still names them.
        for parent in ("HEAD^1", "HEAD^2"):
            mutate_shared._git(root, "rev-parse", "--verify", "-q", parent + "^{commit}")
        files = mutate_shared._changed_files(root, "HEAD^1", "HEAD")
    except ValueError as error:
        say("cannot read the change: HEAD must be a merge commit with both parents. Check out the pull request "
            "with fetch-depth: 2. (%s)" % error)
        return 1
    # A pull request head whose tip merges main has two parents too, and HEAD^1..HEAD is then main's change.
    sha = os.environ.get("GITHUB_SHA")
    if sha and mutate_shared._git(root, "rev-parse", "HEAD").strip() != sha:
        say("HEAD is not GITHUB_SHA %s. Check out the pull request's merge commit, the default ref of "
            "actions/checkout, with fetch-depth: 2." % sha)
        return 1
    head = os.environ.get("GITHUB_HEAD_REF", "")
    if head and head.startswith(batch_prefix()):
        say("a %s head picks no test file; this run proves no test" % batch_prefix(), summary=True)
        return 0

    parts, picked = picked_suites(root, profiles[name], files)
    edited = len(picked)
    if shard:
        picked = shard_of(picked, shard, seconds)
    unrun = sorted(set(files) - {suite for _index, suite in picked})
    if unrun:
        say("not run here: %s" % ", ".join(unrun))
    if not picked:
        if shard:
            say("shard %s holds none of the %d edited test files; this run proves no test" % (args.shard, edited), summary=True)
        else:
            say("no edited test file among %d changed files; this run proves no test" % len(files), summary=True)
        return 0

    with installed(root, parts) as (folders, why):
        if why:
            say("install failed, so no test ran: %s" % why, summary=True)
            return 1
        results = [run(root, parts[index], suite, folders[index]) for index, suite in picked]
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
