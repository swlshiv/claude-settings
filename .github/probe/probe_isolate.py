"""Throwaway: run one guard shard so that a case with a hidden need goes red.

    probe_isolate.py isolate|reverse|both <i>/<n> [--jobs]

isolate: every lazily built test folder that a case does not name, or that no named one needs, is moved away while the
case runs. A case that then gives another verdict reached a folder that only an earlier case had built.
reverse: the shard's cases and log checks run last to first. A check that then fails leans on what ran before it.
both: isolate for the cases, by what materialize_for itself builds for a case, then each log check with the hook's clock 3000 s old.
--jobs: one process per CPU, each with its own part of the shard.
"""
import importlib.util
import os
import shutil
import subprocess
import sys
import time

mode, shard = sys.argv[1:3]
index, count = map(int, shard.split("/"))
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.environ.get("GITHUB_WORKSPACE") or os.getcwd()

if sys.argv[3:] == ["--jobs"]:
    jobs = os.cpu_count() or 1
    parts = []
    for j in range(jobs):
        name = os.path.join(os.environ.get("RUNNER_TEMP") or ".", "iso-part-%d.out" % j)
        out = open(name, "wb")
        parts.append((subprocess.Popen([sys.executable, os.path.abspath(__file__), mode, "%d/%d" % (index + j * count, count * jobs)],
                                       stdout=out, stderr=subprocess.STDOUT), name))
    # Each part's lines go out as they come, so the hang stop sees work and not one repeated line.
    started = time.time()
    readers = [open(name, "rb") for _, name in parts]
    held = [b""] * len(parts)
    rows = [[] for _ in parts]
    running = True
    while running:
        running = any(p.poll() is None for p, _ in parts)
        for n, reader in enumerate(readers):
            lines = (held[n] + reader.read()).split(b"\n")
            held[n] = lines.pop()
            for line in lines:
                line = line.decode("utf-8", "replace").rstrip("\r")
                rows[n].append(line)
                print(line, flush=True)
        time.sleep(0.5)
    bad = 0
    print("===== the verdict of each part")
    for n, (proc, name) in enumerate(parts):
        for row in rows[n]:
            if row.startswith(("FAIL", "test_guard", "PROBE", "Traceback", "fixture", "GUARD_SHARD")) or "Error" in row[:60]:
                print(row)
        if proc.returncode:
            bad = 1
            print("part exit %d, its last lines:" % proc.returncode)
            print("\n".join(rows[n][-6:]))
    print("probe %s %s: %d s, %s" % (mode, shard, time.time() - started, "RED" if bad else "GREEN"))
    sys.exit(bad)

for name in ("GUARD_TESTS", "GUARD_FAMILY", "MUTATE_ONLY", "GUARD_SECTIONS", "GUARD_SECTION_DIR"):
    os.environ.pop(name, None)
os.environ["GUARD_SHARD"] = shard
os.environ["GUARD_JOBS"] = "1"
path = os.path.join(REPO, "hooks", "test_guard.py")
spec = importlib.util.spec_from_file_location("tg_probe", path)
tg = importlib.util.module_from_spec(spec)
sys.modules["tg_probe"] = tg
sys.path.insert(0, os.path.dirname(path))
spec.loader.exec_module(tg)

if mode == "reverse":
    whole = len(tg.CASES)
    real_shard_of = tg.shard_of
    tg.shard_of = lambda items, part: real_shard_of(items, part)[::-1] if len(items) >= whole else real_shard_of(items, part)
elif mode in ("isolate", "both"):
    if mode == "isolate":
        tg.LOG_CHECKS = []
        tg.macos_arm_problems = lambda: []  # it wants the log checks, which this mode leaves out
    named = []  # what the harness itself builds for the case at hand
    away = tg.ROOT + "-away"
    os.makedirs(away, exist_ok=True)
    ident_of, paths, stack, needs, built = {}, {}, [], {}, set()
    for key, once in list(tg.LAZY.items()):
        ident_of[key] = id(once)
        paths.setdefault(id(once), []).append(key)

    def watched(ident, once):
        def call():
            if stack:
                needs.setdefault(stack[-1], set()).add(ident)
            else:
                named.append(ident)
            if ident in built:
                return
            stack.append(ident)
            try:
                once()
            finally:
                stack.pop()
            built.add(ident)
        return call

    for key, once in list(tg.LAZY.items()):
        tg.LAZY[key] = watched(id(once), once)
    real_decide = tg.decide
    seen = {"cases": 0, "moved": 0, "locked": 0, "kept": 0, "remade": 0, "named in full": 0, "named": 0}

    def decide(case):
        fields = [case.get(k) for k in ("cwd", "env_path", "config", "transcript", "raw", "guard")]
        fields += list(case.get("tool_input", {}).values())
        text = tg.slash(" ".join(str(f) for f in fields if f is not None))
        outer = named[:]  # a builder may ask for a verdict of its own while it builds for the case above it
        del named[:]
        tg.materialize_for(case)
        in_full = {i for k, i in ident_of.items() if k in text}
        seen["named in full"] += len(in_full)
        seen["named"] += len(set(named))
        visible, todo = set(), list(named) if mode == "both" else list(in_full)
        named[:] = outer
        while todo:
            ident = todo.pop()
            if ident not in visible:
                visible.add(ident)
                todo.extend(needs.get(ident, ()))
        shown = [k for i in visible for k in paths[i]]
        gone = []
        for key in sorted((k for i in built - visible for k in paths[i]), key=len):
            if any(s == key or s.startswith(key + "/") or key.startswith(s + "/") for s in shown):
                seen["kept"] += 1
                continue
            if any(key.startswith(g + "/") for g, _ in gone) or not os.path.lexists(key):
                continue
            to = os.path.join(away, str(len(gone)))
            try:
                os.rename(key, to)
            except OSError:
                seen["locked"] += 1
                continue
            gone.append((key, to))
        seen["cases"] += 1
        seen["moved"] += len(gone)
        try:
            return real_decide(case)
        finally:
            for key, to in reversed(gone):
                if os.path.lexists(key):  # the run made one of its own there
                    seen["remade"] += 1
                    shutil.rmtree(key, ignore_errors=True) if os.path.isdir(key) and not os.path.islink(key) else os.remove(key)
                for wait in range(50):
                    try:
                        os.rename(to, key)
                        break
                    except OSError:
                        time.sleep(0.1)
                else:
                    print("PROBE could not put back %s" % key, flush=True)

    tg.decide = decide
elif mode == "stale":
    # Log checks alone, each with the hook's clock 3000 s old, as in a slow part with no earlier check that reloads the guard.
    tg.CASES = []
    tg.macos_arm_problems = lambda: []

    def aged(check):
        def run():
            merge_module = sys.modules.get("guard_merge")
            if merge_module is not None:
                merge_module.HOOK_START = time.monotonic() - 3000
            return check()
        return run

    tg.LOG_CHECKS = tuple((label, aged(check)) for label, check in tg.LOG_CHECKS)
if mode == "both":
    real_beat, aged_checks = tg.beat, []

    def beat(what, *rest, **more):
        out = real_beat(what, *rest, **more)
        module = sys.modules.get("guard_merge")
        if what == "log check, before it runs" and module is not None:
            module.HOOK_START = time.monotonic() - 3000
            aged_checks.append(1)
        return out

    tg.beat = beat
rc = tg.main()
if mode == "both":
    print("PROBE both: %d log checks began with an old clock" % len(aged_checks))
if mode in ("isolate", "both"):
    print("PROBE isolate: %r" % seen)
    shutil.rmtree(away, ignore_errors=True)
sys.exit(rc)
