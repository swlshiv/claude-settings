#!/usr/bin/env python3
"""Old path of swlshiv_precompaction.py, kept for one release (decision precompact-handoff, item 21).

Live sessions' installed settings still run this file, and loaded hooks still import this name. A run
hands argv, stdin and the exit code to the new script. An import returns the new module itself, so a
caller and a patch reach the same functions. It forwards a load by name or a run, not a
spec_from_file_location load, which keeps this file's own empty module object.
"""
import os
import sys

_HERE = os.path.dirname(os.path.realpath(__file__))

if __name__ == "__main__":
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    import runpy

    runpy.run_path(os.path.join(_HERE, "swlshiv_precompaction.py"), run_name="__main__")
else:
    sys.path.insert(0, _HERE)
    import swlshiv_precompaction

    sys.modules[__name__] = swlshiv_precompaction
