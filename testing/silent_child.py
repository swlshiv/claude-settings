"""A silent, idle child that can answer late, for a caller that must stop it on a hang (decision hang-stop).

It replaces the picked child at whichever start the caller uses: run, run_until_hang or Popen. To read how a `run` call ended, with its
window cut to 1 s, use silent_starts (hooks/test_nowindow.py). Inside `silent_child(nowindow, picks, answer)` a start through hooks/_nowindow.py whose argv `picks` accepts runs a child that prints
nothing and uses no CPU for SILENT_S seconds, and then prints `answer`, the good answer, with exit 0. The hang stop's window is WINDOW
seconds. A caller under a hang stop stops the child and never reads `answer`. A caller under a total limit above SILENT_S waits it out
and reads `answer`. Every other start runs as it was. It yields the list of picked starts, so a case can show the call was reached.
"""
import contextlib
import os
import sys
from unittest import mock

WINDOW = 2     # the hang stop's window in a case
SILENT_S = 6 * WINDOW  # well above the window, and below every total limit these calls had (30 s or more)

CHILD = "import sys, time\ntime.sleep(%d)\nsys.stdout.write(%r)\n"


@contextlib.contextmanager
def silent_child(nowindow, picks, answer=""):
    reached = []

    def swap(args):
        if isinstance(args, (list, tuple)) and picks(list(args)):
            reached.append(True)
            return [sys.executable, "-c", CHILD % (SILENT_S, answer)]
        return args

    def swapped(real):
        return lambda args, *rest, **kwargs: real(swap(args), *rest, **kwargs)

    watch = nowindow._watch

    def short(hang, *args, **kwargs):
        return watch(min(hang, WINDOW) if hang else hang, *args, **kwargs)

    with mock.patch.dict(os.environ, {"VERDICT_HANG_SECONDS": str(WINDOW)}), \
            mock.patch.object(nowindow, "HANG_SECONDS_DEFAULT", WINDOW), mock.patch.object(nowindow, "_watch", short), \
            mock.patch.object(nowindow, "run", swapped(nowindow.run)), \
            mock.patch.object(nowindow, "run_until_hang", swapped(nowindow.run_until_hang)), \
            mock.patch.object(nowindow, "Popen", swapped(nowindow.Popen)):
        yield reached
