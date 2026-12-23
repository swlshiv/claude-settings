"""Probe only: run hooks/mutate_guard.py's main with a timed run_suite, and print the time of each suite run by target."""
import collections
import os
import sys
import threading
import time

ROOT = os.getcwd()
sys.path.insert(0, os.path.join(ROOT, "hooks"))
sys.path.insert(0, os.path.join(ROOT, "lint"))
import mutate_guard as g  # noqa: E402

START = time.perf_counter()
took = collections.defaultdict(list)
lock = threading.Lock()
real = g.run_suite
by_suite = {}
for target, (_path, suite, variable, _stem) in g.TARGETS.items():
    by_suite.setdefault((suite, variable), []).append(target)


def timed(suite, variable, copy_path, config_dir, only=None):
    begin = time.perf_counter()
    result = real(suite, variable, copy_path, config_dir, only)
    seconds = time.perf_counter() - begin
    folder = os.path.relpath(copy_path, os.path.dirname(config_dir)).split(os.sep)[0]
    kind = "control" if "clean_layout" in folder else "mutant"
    with lock:
        took[(kind, os.path.basename(suite), folder.split("_")[0])].append((seconds, begin - START, len(result[2]), only, folder))
    return result


g.run_suite = timed
sys.argv = ["hooks/mutate_guard.py"]
code = g.main()
print("TOTAL %.0f s, exit %s" % (time.perf_counter() - START, code), flush=True)
for key, values in sorted(took.items()):
    seconds = [v[0] for v in values]
    print("SUITE %s: %d runs, sum %.0f s, mean %.1f s, max %.1f s" % (" ".join(key), len(values), sum(seconds), sum(seconds) / len(seconds), max(seconds)))
rows = sorted((v + key for key, values in took.items() for v in values), reverse=True)
for seconds, begin, ran, only, folder, *key in rows[:40]:
    print("SLOW %.1f s, from %.0f s, %d case lines, %s | %s" % (seconds, begin, ran, " ".join(key), str(only)[:90]))
fast = sorted(v[0] for key, values in took.items() for v in values)
print("SPREAD " + ", ".join("%d%% %.1f s" % (q, fast[min(len(fast) - 1, len(fast) * q // 100)]) for q in (5, 25, 50, 75, 90, 95, 99)))
sys.exit(code)
