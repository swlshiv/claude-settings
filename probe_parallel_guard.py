"""Probe only: run several shards of hooks/test_guard.py at once on one runner. Args: the shard numbers' first, count, and total.

Prints each process's exit, wall time, CPU time and FAIL lines, then the slowest cases by the repository's own case-times rows."""
import glob
import json
import os
import subprocess
import sys
import threading
import time

first, count, total = (int(a) for a in sys.argv[1:])
root = os.getcwd()
temp = os.environ["RUNNER_TEMP"]
done = {}


def run(index):
    own = os.path.join(temp, "p%d" % index)
    os.makedirs(own, exist_ok=True)
    env = dict(os.environ, GUARD_SHARD="%d/%d" % (index, total))
    if first == 13:  # one job of the four records case times, so the other three show the plain wall time
        env.update(CASE_TIMES="1", RUNNER_TEMP=own, PYTHONPATH=os.path.join(root, "testing", "case_times"))
    log = os.path.join(temp, "log%d.txt" % index)
    begin = time.perf_counter()
    with open(log, "wb") as out:
        child = subprocess.Popen([sys.executable, "hooks/test_guard.py"], env=env, stdout=out, stderr=subprocess.STDOUT)
        _pid, status, usage = os.wait4(child.pid, 0)
    done[index] = (os.waitstatus_to_exitcode(status), time.perf_counter() - begin, usage.ru_utime + usage.ru_stime, log)


begin = time.perf_counter()
threads = [threading.Thread(target=run, args=(index,)) for index in range(first, first + count)]
for thread in threads:
    thread.start()
for thread in threads:
    thread.join()
print("WALL %.0f s for shards %d to %d of %d at once, %d CPUs" % (time.perf_counter() - begin, first, first + count - 1, total, os.cpu_count()))
for index, (code, wall, cpu, log) in sorted(done.items()):
    text = open(log, encoding="utf-8", errors="replace").read()
    lines = text.splitlines()
    print("SHARD %d/%d exit %s wall %.0f s cpu %.0f s | %s" % (index, total, code, wall, cpu, lines[-1][:160] if lines else ""))
    for line in lines:
        if line.startswith("FAIL"):
            print("    " + line[:400])
rows = []
for path in glob.glob(os.path.join(temp, "p*", "case-times", "*.jsonl")):
    rows += [json.loads(line) for line in open(path, encoding="utf-8") if line.strip()]
total_s = sum(r["s"] + r.get("fixture_s", 0.0) for r in rows)
print("CASES %d, sum %.0f s" % (len(rows), total_s))
rows.sort(key=lambda r: -(r["s"] + r.get("fixture_s", 0.0)))
for r in rows[:45]:
    print("CASE %.1f s (fixture %.1f) [%s] %s" % (r["s"] + r.get("fixture_s", 0.0), r.get("fixture_s", 0.0), r["group"], r["case"][:130]))
for cut in (0.25, 0.5, 1, 2, 5, 10):
    part = [r for r in rows if r["s"] + r.get("fixture_s", 0.0) >= cut]
    print("OVER %.2f s: %d cases, %.0f s" % (cut, len(part), sum(r["s"] + r.get("fixture_s", 0.0) for r in part)))
groups = {}
for r in rows:
    groups.setdefault(r["group"], []).append(r["s"] + r.get("fixture_s", 0.0))
for name, values in sorted(groups.items(), key=lambda kv: -sum(kv[1]))[:25]:
    print("FAMILY %-28s %6.0f s in %5d cases" % (name, sum(values), len(values)))
sys.exit(1 if any(v[0] for v in done.values()) else 0)
