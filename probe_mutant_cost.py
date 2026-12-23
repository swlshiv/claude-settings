"""Where the time of a guard mutant goes, on a CI runner. Run from the repository root. Prints lines that start with a tag."""
import json
import marshal
import os
import resource
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor

ROOT = os.getcwd()
sys.path.insert(0, os.path.join(ROOT, "hooks"))
sys.path.insert(0, os.path.join(ROOT, "lint"))
import _guard_sections  # noqa: E402
import mutate_guard as g  # noqa: E402
import mutate_shared as ms  # noqa: E402
import tracked_tree  # noqa: E402

P = time.perf_counter


def kids():
    r = resource.getrusage(resource.RUSAGE_CHILDREN)
    return r.ru_utime + r.ru_stime


def say(*parts):
    print(*parts, flush=True)


rows = [g.mutation_parts(e) for e in g.MUTATIONS]
say("CPUS", os.cpu_count(), "ROWS", len(rows))
t = P()
for label, old, new, target, required, only_on in rows:
    if target in ("guard", "audit"):
        ms.find_anchor(g.HERE, old)
say("ANCHORS as today %.1f s" % (P() - t))
t = P()
texts = []
for path in ms.anchor_files(g.HERE):
    with open(path, encoding="utf-8") as handle:
        texts.append(handle.read())
for label, old, new, target, required, only_on in rows:
    if target in ("guard", "audit"):
        assert sum(text.count(old) for text in texts) == 1, label
say("ANCHORS one read of %d files %.1f s" % (len(texts), P() - t))

t = P()
sections = _guard_sections.read(os.path.join(ROOT, "tests", "guard"))
size = sum(len(text) for _, _, text in sections)
codes = [compile(text, name, "exec") for name, _, text in sections]
compiled = P() - t
blob = [marshal.dumps(code) for code in codes]
t = P()
for item in blob:
    marshal.loads(item)
say("SECTIONS %d files %.1f MB: compile %.2f s, load of saved code %.2f s" % (len(sections), size / 1e6, compiled, P() - t))

sources = {}
for name, (path, _suite, _variable, _stem) in g.TARGETS.items():
    with open(path, encoding="utf-8") as handle:
        sources[name] = handle.read()
work = tempfile.mkdtemp(prefix="probe-mutant-")
t = P()
ms.guard_tree(work)
tracked_tree.copy_tracked(work, *g.GUARD_READ_FOLDERS, root=ROOT)
g.lay_out_guard_reads(work)
say("WORK layout %.2f s" % (P() - t))

guard_rows = [r for r in rows if r[3] == "guard" and not ms.skip_reason(r[5])]
sample = guard_rows[:: max(1, len(guard_rows) // 12)][:12]


def one(row, tag=""):
    label, old, new, target, required, only_on = row
    _path, suite, variable, _stem = g.TARGETS[target]
    a = P()
    copy = g.lay_out(sources, work, target, tag + label, old, new)
    laid = P() - a
    cfg = os.path.join(work, "cfg_" + ms.safe_name(tag + label))
    os.makedirs(cfg, exist_ok=True)
    c, a = kids(), P()
    code, red, ran, seen = g.run_suite(suite, variable, copy, cfg, required)
    return laid, P() - a, kids() - c, code, len(red), len(ran), label, copy, cfg


alone = []
for row in sample:
    got = one(row)
    alone.append(got)
    say("MUTANT alone: layout %.2f s, suite wall %.2f s, cpu %.2f s, exit %s, %d red of %d run | %s" % (got[:6] + (got[6][:90],)))
say("MUTANT mean alone: layout %.2f, wall %.2f, cpu %.2f" % tuple(statistics.mean(x[i] for x in alone) for i in range(3)))
a, c = P(), kids()
with ThreadPoolExecutor(4) as pool:
    four = list(pool.map(lambda row: one(row, "four "), sample))
say("MUTANT four at a time: %.2f s wall a mutant, %.2f s cpu a mutant, mean layout %.2f s" % (
    (P() - a) / len(sample), (kids() - c) / len(sample), statistics.mean(x[0] for x in four)))

payload = json.dumps({"tool_name": "Bash", "tool_input": {"command": "ls"}, "hook_event_name": "PreToolUse"})


def start(copy, cfg, **more):
    env = dict(os.environ, CLAUDE_CONFIG_DIR=cfg, **more)
    c, a = kids(), P()
    subprocess.run([sys.executable, copy], input=payload, text=True, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd=work)
    return P() - a, kids() - c


copy, cfg = alone[0][7], alone[0][8]
say("GUARD start, no bytecode kept: wall %.2f cpu %.2f" % start(copy, cfg, PYTHONDONTWRITEBYTECODE="1"))
prefix = os.path.join(work, "pyc-probe")
say("GUARD start, first of a kept cache: wall %.2f cpu %.2f" % start(copy, cfg, PYTHONPYCACHEPREFIX=prefix))
say("GUARD start, second of a kept cache: wall %.2f cpu %.2f" % start(copy, cfg, PYTHONPYCACHEPREFIX=prefix))

for target, run in g.run_controls(sources, work, g.MUTATIONS).items():
    c, a = kids(), P()
    code, red, ran, seen = run()
    say("CONTROL %-10s wall %.1f s cpu %.1f s, exit %s, %d run" % (target, P() - a, kids() - c, code, len(ran)))

row = next(x for x in alone)
env = dict(os.environ, GUARD_UNDER_TEST=row[7], CLAUDE_CONFIG_DIR=row[8])
required = next(r[4] for r in sample if r[0] == row[6])
done = subprocess.run([sys.executable, os.path.join(ROOT, "one_run_profile.py"), ROOT, required], env=env, stdout=subprocess.DEVNULL,
                      stderr=subprocess.PIPE, text=True)
for line in done.stderr.splitlines()[:75]:
    say("PROFILE", line[:170])
shutil.rmtree(work, ignore_errors=True)
