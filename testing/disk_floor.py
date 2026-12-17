"""One stand-in for the disk floor that the lane lint and the ready checks refuse at (merge.refuse_full_disk, decision machine-load-brake).

The floor reads this host's home and temp drives, and a full drive makes it refuse. So a case that runs the lane lint or the ready
checks, in process or in a child process, must stand it in, or the case turns red on a full disk. A case that tests the floor
patches merge.refuse_full_disk with its own stand-in, as DiskFloorFirst does.

    import disk_floor
    disk_floor.start_clear()                    # module setUp: the floor passes at once until the module's cleanup

A child process that runs merge.main calls start_clear() itself, before main, since a patch in the test process does not reach it.

The mid-run stop (the wrappers bin/verdict and bin/compile-queue end a child when a drive falls under the floor) reads the same drives,
through guard_load_brake._read_disk. This module is its one stand-in too:

    patch = disk_floor.start(home=[(4.0, 100.0), (3.0, 100.0)], temp=(), log=path)   # in process; patch.stop() at cleanup
    disk_floor.LAUNCHER                                                              # a `python -c` launcher for a child process

LAUNCHER reads STAND_IN_ENV (JSON: {"home": [...], "temp": [...], "log": path}), stands the drives in, then runs its argv[0] as a
script with the rest of argv, as the wrapper's own file would run. Each drive's list is read in turn, its last entry repeating; an
entry is (GB free, GB total), or "raise" for a drive that cannot be read. A drive with no list reads clear. Each read appends
"<pid> <drive>" to the log, so a case counts the reads a process made and names who made them.
"""
import json
import os
import sys
import tempfile
import unittest.mock

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(_HERE), "merge"))
sys.path.append(os.path.join(os.path.dirname(_HERE), "hooks"))  # guard_load_brake, the one read of the drives

import _nowindow  # noqa: E402  the disk stop's one home: its nest variable is read here, not copied

CLEAR = (500.0, 926.0)  # a drive with room: (GB free, GB total)
STAND_IN_ENV = "DISK_STAND_IN"  # the variable LAUNCHER reads: the JSON of the drive lists and the log path
NEST_ENV = _nowindow.DISK_NEST_ENV  # the variable a verdict sets for its child, so a verdict inside another does not watch


def stand_in_env(home=(), temp=(), log=None):
    """The environment that stands the drives in for a child started through LAUNCHER: each drive's list of reads, and the read log."""
    return {STAND_IN_ENV: json.dumps({"home": list(home), "temp": list(temp), "log": log})}


def clear(*_args, **_kwargs):
    """The floor that refuses nothing: it takes refuse_full_disk's arguments and returns None."""
    return None


def start_clear():
    """For a module's setUpModule, or a child process before merge.main: merge.refuse_full_disk is `clear` until the module's cleanup."""
    import merge
    patch = unittest.mock.patch.object(merge, "refuse_full_disk", clear)
    patch.start()
    unittest.addModuleCleanup(patch.stop)


class ScriptedDrives:
    """guard_load_brake._read_disk, stood in: the read of each drive steps through its list, the last entry repeating."""

    def __init__(self, home=(), temp=(), log=None):
        self.lists = {"home": list(home), "temp": list(temp)}
        self.at = {"home": 0, "temp": 0}
        self.log = log

    def __call__(self, path=None):
        drive = "temp" if path == tempfile.gettempdir() else "home"
        if self.log:
            with open(self.log, "a", encoding="utf-8") as handle:
                handle.write("%d %s\n" % (os.getpid(), drive))
        steps = self.lists[drive] or [CLEAR]
        value = steps[min(self.at[drive], len(steps) - 1)]
        self.at[drive] += 1
        if value == "raise":
            raise OSError("an unread drive (stand-in)")
        return tuple(value)


def start(home=(), temp=(), log=None):
    """Stands the drive read in for this process, from now until the returned patch is stopped (the caller's cleanup). -> the patch."""
    import guard_load_brake
    patch = unittest.mock.patch.object(guard_load_brake, "_read_disk", ScriptedDrives(home, temp, log))
    patch.start()
    return patch


def launch_from_env():
    """LAUNCHER's first step: the drive lists from STAND_IN_ENV, stood in for the rest of this process."""
    spec = json.loads(os.environ[STAND_IN_ENV])
    start(spec.get("home", ()), spec.get("temp", ()), spec.get("log"))


LAUNCHER = ("import os, runpy, sys\n"
            "sys.path.insert(0, %r)\n"
            "import disk_floor\n"
            "disk_floor.launch_from_env()\n"
            "sys.argv = sys.argv[1:]\n"
            "runpy.run_path(sys.argv[0], run_name='__main__')\n") % _HERE


def read_log(log):
    """-> [(pid, drive)] for each read the log holds, in order. A missing log holds none."""
    if not os.path.exists(log):
        return []
    with open(log, encoding="utf-8") as handle:
        return [(int(pid), drive) for pid, drive in (line.split() for line in handle if line.strip())]
