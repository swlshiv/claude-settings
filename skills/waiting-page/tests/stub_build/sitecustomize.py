"""The stand-in for skills/roadmap/build.py in the store_write and export_page cases, so no case pays a real build.

tests/status_stub.py puts this folder on PYTHONPATH, so each python the script under test starts loads this file. A start
of roadmap/build.py then runs this file in its place, and an in-process `import build` gets its `main`. It takes the flags
build.py takes, logs its argv, and writes the status file with `build.stepsTree`, the tree id of roadmap/data/steps on the
record branch, and the `build.live` and `build.stalled` of a real build with no --live file. STUB_BUILD_MODE: `fail` writes no file and exits 1; `red` writes the file and exits 1, as a real build does
when it reports a stalled step; `landed` writes the file with one `build.landed` mark, for step s-two.
"""
import json
import os
import subprocess
import sys
import types

LOG = os.environ.get("STUB_BUILD_LOG")
HOOKS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "hooks")

NO_LIVE = {"live": {"read": "unknown (no --live file)", "threads": None, "threadsWhy": "unknown (no thread list)"},
           "stalled": {"why": "unknown (no --live file)", "steps": None}}


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    with open(LOG, "a", encoding="utf-8") as handle:
        handle.write(json.dumps(argv) + "\n")

    def flag(name, default=None):
        for at, word in enumerate(argv):
            if word == name:
                return argv[at + 1]
            if word.startswith(name + "="):
                return word[len(name) + 1:]
        return default

    mode = os.environ.get("STUB_BUILD_MODE")
    if mode == "fail":
        print("--status-json: no status file was written (stub)", file=sys.stderr)
        raise SystemExit(1)
    repo, branch = flag("--repo", os.getcwd()), flag("--record-branch", "roadmap")

    sys.path.insert(0, HOOKS)
    import _nowindow  # the one start of a child with no console window (hooks/_nowindow.py)

    def git(*args):
        return _nowindow.run(["git", "-C", repo, *args], capture_output=True, text=True).stdout.strip()

    ref = "HEAD"
    if git("symbolic-ref", "--quiet", "--short", "HEAD") != branch:
        git("fetch", "--quiet", "origin", "+refs/heads/%s:refs/remotes/origin/%s" % (branch, branch))
        ref = "origin/" + branch
    data = {"steps": {}, "build": {"builtAt": "2026-12-03T00:00:00+00:00", "builtBy": "stub",
                                   "stepsTree": git("rev-parse", "%s:roadmap/data/steps" % ref), **NO_LIVE}}
    if mode == "landed":
        data["build"]["landed"] = {"s-two": ["#3"]}
    with open(flag("--status-json"), "w", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(data, sort_keys=True, indent=2) + "\n")
    if mode == "red":
        raise SystemExit(1)


def _is_build(word):
    if not isinstance(word, (str, os.PathLike)):
        return False
    path = os.path.realpath(os.fspath(word))
    return os.path.basename(path) == "build.py" and os.path.basename(os.path.dirname(path)) == "roadmap"


if __name__ == "__main__":
    sys.path.insert(0, HOOKS)
    import utf8_streams  # the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    main()
elif LOG:
    _start = subprocess.Popen.__init__

    def _popen(self, args, *more, **kw):
        if isinstance(args, (list, tuple)):
            args = [os.path.abspath(__file__) if _is_build(word) else word for word in args]
        _start(self, args, *more, **kw)

    subprocess.Popen.__init__ = _popen
    sys.modules["build"] = types.ModuleType("build")
    sys.modules["build"].main = main
