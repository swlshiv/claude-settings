"""A silent, idle child that can answer late, for a caller that must stop it on a hang (decision hang-stop).

It replaces the picked child at whichever start the caller uses: run, run_until_hang or Popen. To read how a `run` call ended, with its
window cut to 1 s, use silent_starts (hooks/test_nowindow.py). Inside `silent_child(nowindow, picks, answer)` a start through hooks/_nowindow.py whose argv `picks` accepts runs a child that prints
nothing and uses no CPU for SILENT_S seconds, and then prints `answer`, the good answer, with exit 0. The hang stop's window is WINDOW
seconds. A caller under a hang stop stops the child and never reads `answer`. A caller under a total limit above SILENT_S waits it out
and reads `answer`. Every other start runs as it was. It yields the list of picked starts, so a case can show the call was reached.

With `then_run=True` the picked start stays silent for `delay` seconds and then runs its own argv, so the answer is
the real one. `window=None` leaves the hang stop's window as it is: a case for a read that is slow but must not be cut.
"""
import contextlib
import os
import sys
from unittest import mock

WINDOW = 2     # the hang stop's window in a case
SILENT_S = 6 * WINDOW  # well above the window, and below every total limit these calls had (30 s or more)

CHILD = "import sys, time\ntime.sleep(%d)\nsys.stdout.write(%r)\n"
THEN_RUN = "import subprocess, sys, time\ntime.sleep(%d)\nsys.exit(subprocess.call(sys.argv[1:]))\n"


class _Swapped(list):
    """The argv that stands in for a picked one. run and run_until_hang hand it on to Popen, which must not swap it
    again: with then_run it still holds the picked words."""


@contextlib.contextmanager
def silent_child(nowindow, picks, answer="", delay=SILENT_S, window=WINDOW, then_run=False):
    reached = []

    def swap(args):
        if isinstance(args, (list, tuple)) and not isinstance(args, _Swapped) and picks(list(args)):
            reached.append(True)
            if then_run:
                return _Swapped([sys.executable, "-c", THEN_RUN % delay, *args])
            return _Swapped([sys.executable, "-c", CHILD % (delay, answer)])
        return args

    def swapped(real):
        return lambda args, *rest, **kwargs: real(swap(args), *rest, **kwargs)

    patches = [mock.patch.object(nowindow, name, swapped(getattr(nowindow, name)))
               for name in ("run", "run_until_hang", "Popen")]
    if window is not None:
        watch = nowindow._watch

        def short(hang, *args, **kwargs):
            return watch(min(hang, window) if hang else hang, *args, **kwargs)

        patches += [mock.patch.dict(os.environ, {"VERDICT_HANG_SECONDS": str(window)}),
                    mock.patch.object(nowindow, "HANG_SECONDS_DEFAULT", window),
                    mock.patch.object(nowindow, "_watch", short)]
    started = []
    try:
        for patch in patches:
            patch.start()
            started.append(patch)
        yield reached
    finally:
        for patch in reversed(started):
            patch.stop()
