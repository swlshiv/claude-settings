"""Check that no record can turn a suite of RECORD_FREE_SUITES (hooks/mutate_guard.py) red.

A records-only queue run leaves those suites out (.github/scripts/ci-scope.sh), so a wrong name there lets a red reach main. This
check clones ROOT's HEAD into a temp folder three times and runs each suite in the clones. It writes nothing in ROOT, and an
uncommitted change of ROOT is in no clone.

    python3 testing/record_free.py [--root ROOT] [SUITE ...]     # exit 0 all ok, 1 a FAIL, 2 an UNKNOWN and no FAIL

Two clones are scrubbed, so that a suite which reads, counts or looks up a record sees another tree. One clone cannot do both,
since a record that a suite needs must be missing in one and changed in the other:
  `gone`: every tracked .md under the record folders is deleted, and each folder holds a few oddly named junk records;
  `junk`: the same, plus a junk record at each record path that the tree tracks, since a suite may take a name from any file,
  at each record path that a tracked non-.md file names, and at docs/decisions/<word>.md for each hyphenated lower-case word
  those files hold: the last two cover a record that does not exist yet.
The records that ci-scope.sh's `unmapped` arm names stay as they are in both: a change to one runs every suite.
The third clone, `plain`, is not scrubbed: it tells a red that the scrub caused from one that was there before.
A red on a scrubbed clone runs a second time there, alone, so that a flake is not reported as a finding.
"""
import argparse
import ast
import concurrent.futures
import errno
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.dont_write_bytecode = True  # a default run imports from ROOT, which takes no write
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(REPO, "hooks"))
import _nowindow  # noqa: E402  the one home of a no-window child start and of the hang stop
import session_setup  # noqa: E402  GIT_LOCATION_VARS
import tracked_tree  # noqa: E402  rm_tree
import utf8_streams  # noqa: E402  the one home of a script's stream mode

SELECTOR = "hooks/mutate_guard.py"
SCOPE_SCRIPT = ".github/scripts/ci-scope.sh"
LIST_NAME = "RECORD_FREE_SUITES"
RECORD_KINDS = ("decisions", "debts", "notes", "plans")  # kinds of lint/layout.json
WORKERS = 2  # suites at once: few, since some suites read the clock
TAIL_LINES = 15  # time-pinned-ok: how much of a red run a person reads; it decides no verdict
JUNK = ("zz junk, no title\t \n\n**What** nothing. See `hooks/nope.py:99999`, decision `zz-none-such`, #999999.\n<!-- rule:zz-anchor -->\n"
        "Kind: nonsense\nHome: nowhere/at-all.txt\nOwner, 99:99 CST Feb 31 2026: \"zz\"\n| a | b |\n|---|\n| 1 | 2 | 3 |\n"
        + "y" * 900 + "\n```bash\nps aux\n")
# Names a record can take that a suite may not expect: each folder of a scrubbed clone holds them, the last one empty.
ODD_NAMES = ("zz a name with spaces.md", "zz-it's-quoted.md", "zz-" + "long-" * 20 + "name.md", "zz-empty.md")
WORD = re.compile(r"(?<![A-Za-z0-9_-])[a-z0-9]+(?:-[a-z0-9]+)+(?![A-Za-z0-9_-])")


def record_folders():
    with open(os.path.join(REPO, "lint", "layout.json"), encoding="utf-8") as handle:
        kinds = json.load(handle)["kinds"]
    return tuple(kinds[name]["path"] + "/" for name in RECORD_KINDS)


def git(where, env, *args):
    """Run git in `where` -> its stdout bytes. A failed call raises RuntimeError."""
    done = _nowindow.run(["git", "-C", where, *args], capture_output=True, env=env)
    if done.returncode != 0:
        raise RuntimeError("git %s failed: %s" % (args[0], done.stderr.decode(errors="replace").strip()))
    return done.stdout


def clone(root, dest, env):
    # --no-hardlinks: the copy shares no file with ROOT.
    done = _nowindow.run(["git", "clone", "-q", "--no-hardlinks", root, dest], capture_output=True, env=env)
    if done.returncode != 0:
        raise RuntimeError("git clone failed: %s" % done.stderr.decode(errors="replace").strip())


def free_list(copy):
    """The tuple of strings named LIST_NAME in the copy's selector, read by ast so none of its code runs. () when unreadable."""
    value = ()
    try:
        with open(os.path.join(copy, SELECTOR), encoding="utf-8") as handle:
            tree = ast.parse(handle.read())
        for node in tree.body:
            if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == LIST_NAME for t in node.targets):
                value = ast.literal_eval(node.value)
    except (OSError, ValueError, TypeError, SyntaxError):
        return ()
    return value if isinstance(value, tuple) and all(isinstance(item, str) for item in value) else ()


def kept_records(copy, folders):
    """The records that the `unmapped` arm of ci-scope.sh names. An unreadable script keeps none, which scrubs more, never less."""
    try:
        with open(os.path.join(copy, SCOPE_SCRIPT), encoding="utf-8") as handle:
            lines = handle.read().splitlines()
    except OSError:
        return set()
    kept = set()
    for line in lines:
        arm = re.match(r"\s*([^#)]+)\)\s*unmapped=1\s*;;", line)
        if arm:
            kept.update(p for p in arm.group(1).strip().split("|") if p.startswith(folders) and p.endswith(".md"))
    return kept


def tracked_files(copy, env):
    return [p for p in git(copy, env, "ls-files", "-z").decode("utf-8", "surrogateescape").split("\0") if p]


def named_records(copy, env, folders):
    """The record paths the `junk` clone holds junk at: each tracked record, each path a tracked non-.md file names, and one
    in decisions for each hyphenated word such a file holds. scrub leaves out the kept ones."""
    path_in_code = re.compile(r"(?:%s)[A-Za-z0-9_./-]*?\.md\b" % "|".join(re.escape(f) for f in folders))
    decisions = folders[RECORD_KINDS.index("decisions")]
    named = set()
    for path in tracked_files(copy, env):
        if path.endswith(".md"):
            if path.startswith(folders):
                named.add(path)
            continue
        try:
            with open(os.path.join(copy, path), encoding="utf-8", errors="replace") as handle:
                text = handle.read()
        except OSError:  # a link to nothing, or a folder
            continue
        named.update(path_in_code.findall(text))
        named.update(decisions + word + ".md" for word in WORD.findall(text))
    return {p for p in named if all(part not in ("", ".", "..") for part in p.split("/"))}


def scrub(copy, env, named):
    """Commit a scrubbed record tree in `copy`: the kept records, the oddly named ones, and junk at each path of `named`."""
    folders = record_folders()
    kept = kept_records(copy, folders)
    for path in tracked_files(copy, env):
        if path.startswith(folders) and path.endswith(".md") and path not in kept:
            os.remove(os.path.join(copy, path))
    odd = {folder + name for folder in folders for name in ODD_NAMES}
    # Case is ignored: on a filesystem that ignores it, another spelling would overwrite a kept record.
    held = {p.lower() for p in kept}
    for path in sorted(odd | set(named)):
        if path.lower() in held:
            continue
        target = os.path.join(copy, path)
        try:
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with open(target, "w", encoding="utf-8", newline="") as handle:
                handle.write("" if path.endswith("/" + ODD_NAMES[-1]) else JUNK)
        except (FileExistsError, NotADirectoryError, IsADirectoryError):  # a file stands where a folder of this path would
            continue
        except OSError as error:  # a word longer than the filesystem takes as a file name
            if error.errno != errno.ENAMETOOLONG:
                raise
    git(copy, env, "add", "-A", "-f")
    # No hook, signature or background maintenance of the user's git config: the last would still write while the copy is removed.
    git(copy, env, "-c", "user.name=record-free", "-c", "user.email=record-free@localhost", "-c", "commit.gpgsign=false",
        "-c", "core.hooksPath=" + os.devnull, "-c", "gc.auto=0", "-c", "maintenance.auto=false",
        "commit", "-q", "--no-verify", "--allow-empty", "-m", "scrub the records")


def run_suite(copy, suite, env):
    """Run one suite to its end in `copy` -> (green, output)."""
    # A suite that finds its checkout by GITHUB_WORKSPACE must find the copy, not ROOT.
    if "GITHUB_WORKSPACE" in env:
        env = dict(env, GITHUB_WORKSPACE=copy)
    code, out, stopped = _nowindow.run_until_hang([sys.executable, suite], cwd=copy, env=env,
                                                  stdin=subprocess.DEVNULL, stderr=subprocess.STDOUT)
    return code == 0 and not stopped, out


def report(line, outputs):
    """Print a verdict line, then the last lines of each red output under the name of its copy."""
    print(line)
    for name, out in outputs.items():
        print("    red on the %s copy:" % name)
        for text in out.splitlines()[-TAIL_LINES:]:
            print("    " + text)
    sys.stdout.flush()


def check(root, suites, work):
    env = {k: v for k, v in os.environ.items() if k not in session_setup.GIT_LOCATION_VARS}
    copies = {name: os.path.join(work, name) for name in ("gone", "junk", "plain")}
    for copy in copies.values():
        clone(root, copy, env)
    suites = list(dict.fromkeys(suites or free_list(copies["plain"])))
    if not suites:
        print("UNKNOWN: %s of %s is empty or unreadable" % (LIST_NAME, SELECTOR))
        return 2
    named = named_records(copies["plain"], env, record_folders())
    scrub(copies["gone"], env, ())
    scrub(copies["junk"], env, named)

    def first_run(suite):
        results = {name: run_suite(copies[name], suite, env) for name in ("gone", "junk")}
        return {name: out for name, (green, out) in results.items() if not green}

    red = {}
    with concurrent.futures.ThreadPoolExecutor(max(1, min(WORKERS, os.cpu_count() or 1))) as pool:
        futures = {pool.submit(first_run, suite): suite for suite in suites}
        for future in concurrent.futures.as_completed(futures):
            outputs = future.result()
            if outputs:
                red[futures[future]] = outputs
            else:
                print("ok %s" % futures[future], flush=True)

    status = 0
    # The pool is done, so no other suite of this check runs beside a second run.
    for suite in (s for s in suites if s in red):
        again = {name: run_suite(copies[name], suite, env) for name in red[suite]}
        still = {name: out for name, (green, out) in again.items() if not green}
        if not still:
            print("ok %s (red once, green on a second run)" % suite, flush=True)
            continue
        green, out = run_suite(copies["plain"], suite, env)
        if green:
            report("FAIL %s: a record can turn it red: take it out of %s" % (suite, LIST_NAME), still)
            status = 1
        else:
            report("UNKNOWN %s: red without the scrub too" % suite, {"plain": out})
            status = status or 2
    return status


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=REPO, help="the checkout to copy (default: the one this script sits in)")
    parser.add_argument("suites", nargs="*", metavar="SUITE", help="suites to run (default: %s)" % LIST_NAME)
    args = parser.parse_args(argv)
    utf8_streams.force_utf8_streams("replace")
    work = os.path.realpath(tempfile.mkdtemp(prefix="record-free-"))
    try:
        return check(os.path.abspath(args.root), args.suites, work)
    except (OSError, RuntimeError, ValueError, KeyError) as error:
        print("UNKNOWN: the check could not run: %s" % error)
        return 2
    finally:
        tracked_tree.rm_tree(work)


if __name__ == "__main__":
    sys.exit(main())
