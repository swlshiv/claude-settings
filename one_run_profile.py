"""Where one filtered run of hooks/test_guard.py spends its CPU time. Args: checkout, case name.

CPU time, not wall time, so a loaded machine does not change the shares. Prints the run's own CPU, its children's CPU, and the top
functions by cumulative own-process CPU."""
import cProfile
import io
import os
import pstats
import resource
import runpy
import sys
import time

root, only = sys.argv[1:]
suite = os.path.join(root, "hooks", "test_guard.py")
os.chdir(root)
os.environ["MUTATE_ONLY"] = only
sys.dont_write_bytecode = True
sys.argv = [suite]
sys.path.insert(0, os.path.dirname(suite))
profile = cProfile.Profile(time.process_time)
wall = time.perf_counter()
code = None
try:
    profile.enable()
    runpy.run_path(suite, run_name="__main__")
except SystemExit as stop:
    code = stop.code
finally:
    profile.disable()
own = resource.getrusage(resource.RUSAGE_SELF)
kids = resource.getrusage(resource.RUSAGE_CHILDREN)
out = io.StringIO()
stats = pstats.Stats(profile, stream=out)
stats.sort_stats("cumulative").print_stats(45)
print("exit", code, "wall %.1f s, own CPU %.2f s, children CPU %.2f s" % (
    time.perf_counter() - wall, own.ru_utime + own.ru_stime, kids.ru_utime + kids.ru_stime), file=sys.__stderr__)
print(out.getvalue(), file=sys.__stderr__)
