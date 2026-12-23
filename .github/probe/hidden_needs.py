"""List the guard cases that reach a lazy fixture without naming its full path in a field materialize_for reads.

Usage: hidden_needs.py <checkout>. Loads the guard suite as a module (it runs no case), then reads each case's fields.
"""
import collections, importlib.util, json, os, re, shutil, sys, time

root = os.path.abspath(sys.argv[1])
path = os.path.join(root, "hooks", "test_guard.py")
for name in ("GUARD_SHARD", "GUARD_JOBS", "GUARD_TESTS", "GUARD_FAMILY", "MUTATE_ONLY", "GUARD_SECTIONS"):
    os.environ.pop(name, None)
t0 = time.time()
spec = importlib.util.spec_from_file_location("tg_hidden", path)
tg = importlib.util.module_from_spec(spec)
sys.path.insert(0, os.path.dirname(path))
spec.loader.exec_module(tg)
print("loaded in %.1f s: %d cases, %d log checks, %d lazy paths" % (time.time() - t0, len(tg.CASES), len(tg.LOG_CHECKS), len(tg.LAZY)))

slash = tg.slash
keys = list(tg.LAZY)
by_once = collections.defaultdict(list)
for k in keys:
    by_once[id(tg.LAZY[k])].append(k)
keyset = set(keys)
SPLIT = re.compile(r"[\s'\"`;|&()<>=,{}\[\]]+")


def named(text):
    return {id(tg.LAZY[k]) for k in keys if k in text}


def owner(p):
    """The lazy path that `p` is, or sits in, else None."""
    while True:
        if p in keyset:
            return p
        up = os.path.dirname(p)
        if up == p or len(up) < 4:
            return None
        p = up


rel_hits, env_hits = [], []
no_cwd = 0
for case in tg.CASES:
    fields = [case.get(k) for k in ("cwd", "env_path", "config", "transcript", "raw", "guard")]
    fields += list(case.get("tool_input", {}).values())
    text = slash(" ".join(str(f) for f in fields if f is not None))
    have = named(text)
    # an env value, the temp folder or the scratchpad folder
    more = [v for v in (case.get("env") or {}).values() if v] + [case.get("scratchpad_dir"), case.get("temp")]
    etext = slash(" ".join(str(f) for f in more if f))
    for once in named(etext) - have:
        env_hits.append((case["name"], case["where"], by_once[once][0]))
    cwd = case.get("cwd")
    if not cwd:
        no_cwd += 1
        continue
    cwd = slash(str(cwd))
    bases, seen = [cwd], set()
    command = slash(" ".join(str(v) for v in case.get("tool_input", {}).values()))
    tokens = [t for t in SPLIT.split(command) if t and not t.startswith(("/", "~", "$", "-"))]
    for _ in range(3):
        new = []
        for base in bases:
            for tok in tokens:
                full = os.path.normpath(os.path.join(base, tok))
                if full in seen:
                    continue
                seen.add(full)
                own = owner(full)
                if own and id(tg.LAZY[own]) not in have:
                    rel_hits.append((case["name"], case["where"], tok, own))
                if any(k.startswith(full + "/") for k in ()):
                    new.append(full)
                if own:
                    new.append(full)
        bases = new
        if not bases:
            break
print("cases with no cwd: %d" % no_cwd)
print("relative: %d hits in %d cases, %d fixtures" % (len(rel_hits), len({h[0] for h in rel_hits}), len({h[3] for h in rel_hits})))
count = collections.Counter(os.path.relpath(h[3], slash(tg.ROOT)) for h in rel_hits)
for k, n in count.most_common(60):
    ex = next(h for h in rel_hits if os.path.relpath(h[3], slash(tg.ROOT)) == k)
    print("  %4d  %-40s  %s  token %r  %s" % (n, k, ex[1], ex[2], ex[0][:110]))
print("env or scratchpad: %d hits in %d cases" % (len(env_hits), len({h[0] for h in env_hits})))
count = collections.Counter(os.path.relpath(h[2], slash(tg.ROOT)) for h in env_hits)
for k, n in count.most_common(40):
    ex = next(h for h in env_hits if os.path.relpath(h[2], slash(tg.ROOT)) == k)
    print("  %4d  %-40s  %s  %s" % (n, k, ex[1], ex[0][:110]))
json.dump({"rel": rel_hits, "env": env_hits}, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "hidden_needs.json"), "w"), indent=0)
for orphan in getattr(tg, "ORPHAN_PIDS", ()):
    try:
        os.kill(orphan, 15)
    except OSError:
        pass
try:
    tg.stop_holders()
except Exception:
    pass
shutil.rmtree(tg.ROOT, ignore_errors=True)
