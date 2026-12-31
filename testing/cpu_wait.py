"""One stand-in for the CPU wait that the lane lint, the ready checks and the compile queue share (hooks/guard_load_brake.py
wait_for_cpu). hooks/guard.py does not re-export it, so the one name to patch is the brake's own.

The wait reads this host's load and has no time cap, so a case that runs the lane lint or the ready checks, in process or in a
child process, must stand it in, or it waits on whatever load the machine carries. A case that tests the wait itself patches
it with its own Recorder.

    import cpu_wait
    recorder = cpu_wait.start_quiet()           # module setUp: every wait returns at once; the module's calls land in recorder.callers
    with cpu_wait.patched(own): ...             # a case with its own Recorder (and its own events list)

A child process that runs merge.main calls start_quiet() itself, before main, since a patch does not reach it.
"""
import contextlib
import os
import sys
import unittest
import unittest.mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "hooks"))

WAIT_NAME = "wait_for_cpu"

# The variables of the caller's environment that `compile-queue run` reads: a suite that runs the queue strips each one, so no case
# takes this session's cloud, CI, slot or load setting.
QUEUE_VARS = ("CI", "GITHUB_ACTIONS", "CLAUDE_CODE_REMOTE", "COMPILE_SLOTS", "COMPILE_SLOT_HELD", "COMPILE_QUEUE_CPUS",
              "COMPILE_QUEUE_HOST", "COMPILE_QUEUE_FROM_SIM_TEST", "COMPILE_QUEUE_WAIT_S", "COMPILE_QUEUE_LOAD_PER_CPU",
              "COMPILE_QUEUE_PLATFORM", "COMPILE_QUEUE_MEMORY_CRITICAL", "COMPILE_QUEUE_SIM_BOOTED", "COMPILE_QUEUE_NEW_LOAD_PER_CPU")


class Recorder:
    """Stands in for the wait. Each call appends ("wait", caller) to `events` and returns at once; `callers` holds the caller
    names in call order. `events` may be a list the case shares with other stand-ins, so the order of calls can be read."""

    def __init__(self, events=None):
        self.events = [] if events is None else events
        self.callers = []

    def __call__(self, caller, *args, **kwargs):
        self.callers.append(caller)
        self.events.append(("wait", caller))


def _home():
    """The brake's own module, where the wait is defined. The only name patched: the callers reach the wait through it."""
    import guard_load_brake
    return guard_load_brake


@contextlib.contextmanager
def patched(recorder):
    """The wait is `recorder` for the block. create=True: a tree without the name still runs the block, and a case asserts the call."""
    with unittest.mock.patch.object(_home(), WAIT_NAME, recorder, create=True):
        yield recorder


def start_quiet():
    """For a module's setUpModule, or a child process before merge.main: the wait is a quiet Recorder until the module's cleanup,
    the brake's critical memory pressure reads False and its compressed share unread, and it sends no run to GitHub, so no case
    judges this Mac's own memory or load. -> that Recorder."""
    recorder = Recorder()
    patch = unittest.mock.patch.object(_home(), WAIT_NAME, recorder, create=True)
    patch.start()
    unittest.addModuleCleanup(patch.stop)
    memory = unittest.mock.patch.object(_home(), "_read_memory_critical", lambda: False, create=True)
    memory.start()
    unittest.addModuleCleanup(memory.stop)
    load = unittest.mock.patch.object(_home(), "busy_reading", lambda caller: "", create=True)
    load.start()
    unittest.addModuleCleanup(load.stop)
    compressed = unittest.mock.patch.object(_home(), "_read_compressed_share", lambda: None, create=True)
    compressed.start()
    unittest.addModuleCleanup(compressed.stop)
    return recorder
