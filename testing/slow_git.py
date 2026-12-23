"""A short hook read window and a `git` that is slow and silent, for a case that runs a real command outside a hook and judges
whether its git reads outlast that window (decision hang-stop). The command runs from this checkout: the window is set in the
process under test, so nothing is copied or listed. POSIX only.

    slow = slow_git.slow(folder)   # run with slow.bin first on PATH and SLOW_GIT_LOG=slow.log
    subprocess.run(slow.python(script, *args), ...)   # a Python command
A shell shim that starts `python3 -I -c` itself takes the window through the `python3` in slow.bin.
"""
import collections
import os
import shutil
import sys

HOOKS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "hooks")
ROW = "hook-read-silence-seconds"  # the row of hooks/limits.json that holds a hook read's silence window
WINDOW = 1  # the fixture's window, in seconds
# Each git call's silence: past WINDOW and the old 10 s total-time cap, far under the stop of a process outside a hook.
DELAY = 12  # time-pinned-ok: how long a fixture's stand-in git stays silent; it stops and limits no run

# Runs first in the process under test. The first read raises on a renamed row, so the case cannot pass on the real window.
SHORT = """import sys
sys.path.insert(0, %r)
import limits
_limit = limits.limit
_limit(%r)
limits.limit = lambda row, *a: %d if row == %r else _limit(row, *a)
""" % (HOOKS, ROW, WINDOW, ROW)

# Then a Python command runs as its own __main__.
AS_MAIN = """import runpy
sys.argv = sys.argv[1:]
runpy.run_path(sys.argv[0], run_name="__main__")
"""

# A killed call leaves a `start` line with no `done` line.
STAND_IN = """#!/bin/sh
echo "start $$ $*" >> "$SLOW_GIT_LOG"
/bin/sleep %d
echo "done $$" >> "$SLOW_GIT_LOG"
exec "%s" "$@"
"""

# `python3 -I -c <code>` runs <code> after SHORT; any other python3 call runs as it came.
PYTHON_STAND_IN = """#!/bin/sh
[ "$1 $2" = "-I -c" ] || exec "%(python)s" "$@"
code=$3
shift 3
exec "%(python)s" -I -c "exec(open(%(short)r).read())
$code" "$@"
"""


class Slow(collections.namedtuple("Slow", "bin log")):
    def python(self, script, *args):
        """The argv that runs `script` with the short window."""
        return [sys.executable, "-c", SHORT + AS_MAIN, script, *args]


def _write(path, text):
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
    os.chmod(path, 0o755)


def slow(dest):
    """Make the stand-ins under `dest`. -> Slow(the folder that holds the slow `git`, the path of its log)."""
    slow_bin = os.path.join(dest, "slow-bin")
    os.makedirs(slow_bin)
    short = os.path.join(dest, "short_window.py")
    _write(short, SHORT)
    _write(os.path.join(slow_bin, "git"), STAND_IN % (DELAY, shutil.which("git")))
    _write(os.path.join(slow_bin, "python3"), PYTHON_STAND_IN % {"python": sys.executable, "short": short})
    return Slow(slow_bin, os.path.join(dest, "slow-git.log"))


def reads(log):
    """(the argument text of each call that started, those among them that were stopped before they finished)."""
    with open(log, encoding="utf-8") as handle:
        lines = [line.split(None, 2) for line in handle.read().splitlines()]
    done = {line[1] for line in lines if line[0] == "done"}
    started = [line for line in lines if line[0] == "start"]
    return [line[2] for line in started], [line[2] for line in started if line[1] not in done]
