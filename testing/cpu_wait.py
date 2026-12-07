"""One stand-in for the CPU wait that the lane lint, the ready checks and the compile queue share (hooks/guard_load_brake.py
wait_for_cpu, also reached through hooks/guard.py).

The wait reads this host's load and has no time cap, so a case that runs the lane lint or the ready checks in process must
stand it in, or it waits on whatever load the machine carries. A case that tests the wait itself patches it with its own
Recorder.

    import cpu_wait
    recorder = cpu_wait.start_quiet()           # module setUp: every wait returns at once; the module's calls land in recorder.callers
    with cpu_wait.patched(own) as own: ...      # a case with its own Recorder (and its own events list)
"""
import contextlib
import os
import sys
import unittest
import unittest.mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "hooks"))

WAIT_NAME = "wait_for_cpu"


class Recorder:
    """Stands in for the wait. Each call appends ("wait", caller) to `events` and returns at once; `callers` holds the caller
    names in call order. `events` may be a list the case shares with other stand-ins, so the order of calls can be read."""

    def __init__(self, events=None):
        self.events = [] if events is None else events
        self.callers = []

    def __call__(self, caller, *args, **kwargs):
        self.callers.append(caller)
        self.events.append(("wait", caller))


def _homes():
    """Both names the wait is reached by: its home, and the guard that re-exports it. A patch on one alone would miss a caller of the other."""
    import guard
    import guard_load_brake
    return [guard_load_brake, guard]


@contextlib.contextmanager
def patched(recorder):
    """The wait is `recorder` for the block. create=True: a tree without the name still runs the block, and a case asserts the call."""
    with contextlib.ExitStack() as stack:
        for home in _homes():
            stack.enter_context(unittest.mock.patch.object(home, WAIT_NAME, recorder, create=True))
        yield recorder


QUIET_LOAD_PER_CPU = "0.5"  # well under the darwin row's 4.0, so a stood-in wait returns at once


def _restore_env(name, previous):
    if previous is None:
        os.environ.pop(name, None)
    else:
        os.environ[name] = previous


def start_quiet():
    """For a module's setUpModule: the wait is a quiet Recorder until the module's cleanup, and the brake's env stand-in for the
    wait's reading (hooks/guard_load_brake.py CPU_WAIT_STAND_IN) is QUIET_LOAD_PER_CPU, so a subprocess a case starts inherits it.
    Both are undone at the module's cleanup. -> the Recorder."""
    import guard_load_brake
    recorder = Recorder()
    for home in _homes():
        patch = unittest.mock.patch.object(home, WAIT_NAME, recorder, create=True)
        patch.start()
        unittest.addModuleCleanup(patch.stop)
    name = guard_load_brake.CPU_WAIT_STAND_IN
    previous = os.environ.get(name)
    os.environ[name] = QUIET_LOAD_PER_CPU
    unittest.addModuleCleanup(_restore_env, name, previous)
    return recorder
