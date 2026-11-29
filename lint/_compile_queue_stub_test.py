"""A stand-in for the compile queue (hooks/compile_queue.py) that takes no slot, writes no log and reads no load.

hooks/test_lease.py runs its compile cases against it with --stand-in lint/_compile_queue_stub_test.py. Each queue case then fails on
its own assert, never on a missing module. It takes the same argv as bin/compile-queue and runs the command after `--` with no queue.
"""
import subprocess
import sys


def slot_count(env, cpus):
    """The stand-in takes no slot count: None matches no slot rule, so the slot case fails on its assert."""
    return None


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] != "run":
        return 0  # `waits` prints nothing here: there is no log to read
    if "--" not in argv:
        return 2
    return subprocess.call(argv[argv.index("--") + 1:])


if __name__ == "__main__":
    sys.exit(main())
