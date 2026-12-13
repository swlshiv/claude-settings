"""One stand-in for the disk floor that the lane lint and the ready checks refuse at (merge.refuse_full_disk, decision machine-load-brake).

The floor reads this host's home and temp drives, and a full drive makes it refuse. So a case that runs the lane lint or the ready
checks, in process or in a child process, must stand it in, or the case turns red on a full disk. A case that tests the floor
patches merge.refuse_full_disk with its own stand-in, as DiskFloorFirst does.

    import disk_floor
    disk_floor.start_clear()                    # module setUp: the floor passes at once until the module's cleanup

A child process that runs merge.main calls start_clear() itself, before main, since a patch in the test process does not reach it.
"""
import os
import sys
import unittest.mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "merge"))


def clear(*_args, **_kwargs):
    """The floor that refuses nothing: it takes refuse_full_disk's arguments and returns None."""
    return None


def start_clear():
    """For a module's setUpModule, or a child process before merge.main: merge.refuse_full_disk is `clear` until the module's cleanup."""
    import merge
    patch = unittest.mock.patch.object(merge, "refuse_full_disk", clear)
    patch.start()
    unittest.addModuleCleanup(patch.stop)
