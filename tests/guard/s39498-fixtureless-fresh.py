# section 39498
# The fixtureless set, checked fresh. A member of FIXTURELESS_CHECKS skips the full fixture build, so it must
# read no lazy fixture that only that build makes. This check holds each member to that. A member must give the
# outcome it gives in one process with every lazy fixture built first, and the same outcome in a fresh child where
# only the lazy fixtures it names are built. The named set is the lazy builders its run calls, which the all-built
# child records per member. Members with the same named set share one fresh child, since each builds exactly that
# set. A member that differs reads a fixture its fresh child did not build, and goes red. The check is opt-in: only
# a run that names its family selects it (OPT_IN in hooks/test_guard.py).

import _nowindow  # noqa: E402  the hang stop's one home (hooks/_nowindow.py)

FRESH_CHILD = r'''
import importlib.util, json, os, shutil, sys
path, mode = sys.argv[1], sys.argv[2]
spec = importlib.util.spec_from_file_location("tg_fresh", path)
tg = importlib.util.module_from_spec(spec)
sys.path.insert(0, os.path.dirname(path))
spec.loader.exec_module(tg)
members = [m for m in tg.FIXTURELESS_CHECKS if m.__name__ != "fixtureless_fresh_check"]
built = []  # while a member runs in the all-built child: the position in LAZY of each lazy builder it calls


def recorded(position, once):
    def call():
        built.append(position)
        once()
    return call


def run(member):
    try:
        ok = member()[0]
    except Exception as err:
        return "raised " + type(err).__name__
    return repr(ok)


if mode == "all":
    for position, key in enumerate(list(tg.LAZY)):
        tg.LAZY[key] = recorded(position, tg.LAZY[key])
    tg.materialize_all()
    out = []
    for m in members:
        del built[:]
        result = run(m)
        out.append([result, sorted(set(built))])
elif mode == "batch":
    out = [run(members[int(i)]) for i in sys.argv[3].split(",")]
print("FRESH " + json.dumps(out))
for orphan in tg.ORPHAN_PIDS:
    try:
        os.kill(orphan, 15)
    except OSError:
        pass
tg.OWNED.kill()
shutil.rmtree(tg.ROOT, ignore_errors=True)
'''

FRESH_DROP_ENV = ("GUARD_FAMILY", "GUARD_TESTS", "MUTATE_ONLY", "GUARD_SHARD", "GUARD_TIMING")
FRESH_WORKERS = 4  # batch children run side by side; each one is its own process and its own run folder


def fixtureless_fresh_check():
    """Each member gives the same outcome in a fresh child with only its named fixtures built as it gives with
    every lazy fixture built. A member that differs reads an unbuilt fixture. Only the outcome is compared: a note
    can carry live numbers, such as disk or memory, that differ between any two processes."""
    import concurrent.futures
    members = [m for m in FIXTURELESS_CHECKS if m.__name__ != "fixtureless_fresh_check"]
    env = {k: v for k, v in os.environ.items() if k not in FRESH_DROP_ENV}
    target = os.path.join(HERE, "test_guard.py")
    hang = _nowindow.hang_seconds_default()

    def child(argv):
        """(the child's result, or None; why there is none). No total time limit: the child is stopped only on a
        hang (decision hang-stop)."""
        # run_until_hang writes the output to a file, not a pipe, since a child's own background process inherits
        # a pipe and would hold the read. It counts that output's growth as work, beside the CPU of the tree.
        # -u: a print waits in no buffer, so an error's own line is the last one.
        code, text, stopped = _nowindow.run_until_hang(
            [sys.executable, "-u", "-c", FRESH_CHILD, target] + argv, hang=hang, env=env, stderr=subprocess.STDOUT)
        if stopped:
            return None, "the child was stopped on a hang: %s %d s" % (stopped, hang)
        lines = text.splitlines()
        results = [line for line in lines if line.startswith("FRESH ")]
        if results:
            return json.loads(results[-1][len("FRESH "):]), ""
        return None, "the child ended with exit %d, last line: %s" % (code, lines[-1][-200:] if lines else "(no output)")

    every, why = child(["all"])
    if every is None or len(every) != len(members):
        return False, "fixtureless: the all-built child gave no result for each of the %d members (%s)" % (
            len(members), why or "it gave %d" % len(every))
    by_named = {}
    for i, (outcome, named) in enumerate(every):
        by_named.setdefault(tuple(named), []).append(i)
    batches = list(by_named.values())

    def run_batch(k):
        return child(["batch", ",".join(str(i) for i in batches[k])])

    with concurrent.futures.ThreadPoolExecutor(max_workers=FRESH_WORKERS) as pool:
        results = list(pool.map(run_batch, range(len(batches))))
    fresh = [None] * len(members)
    reasons = [""] * len(members)
    for idxs, (got, why) in zip(batches, results):
        for pos, i in enumerate(idxs):
            reasons[i] = why
            if got is not None and pos < len(got):
                fresh[i] = got[pos]
    differ = [i for i in range(len(members)) if fresh[i] is None or fresh[i] != every[i][0]]
    if not differ:
        return True, "%d members give the same outcome fresh, with only their named fixtures built, as with every fixture built; %d fresh children" % (
            len(members), len(batches))
    i = differ[0]
    member = members[i]
    got = fresh[i] if fresh[i] is not None else "no result (%s)" % reasons[i]
    return False, "fixtureless: %d of %d members differ; first, %s (%s:%d), gives %s fresh but %s with every fixture built: it reads an unbuilt fixture" % (
        len(differ), len(members), member.__qualname__, os.path.basename(member.__code__.co_filename),
        member.__code__.co_firstlineno, got, every[i][0])


LOG_CHECKS_EXTRA.append(("fixtureless: each member gives the result it gives with every fixture built, fresh with only its named fixtures built", fixtureless_fresh_check))
LOG_FAMILY["fixtureless: each member gives the result it gives with every fixture built, fresh with only its named fixtures built"] = "fixtureless"
FIXTURELESS_CHECKS.add(fixtureless_fresh_check)


# The check's children are stopped only on a hang (decision hang-stop). Each case below runs the check with a small
# stand-in program as its child and two stand-in members, so no real member and no fixture runs.
FRESH_STUB = r'''
import json, sys, time
mode = sys.argv[2]
if mode == STUCK:
    if HOW == "silent":
        time.sleep(30)
    elif HOW == "error":
        print("an earlier line, on stdout")
        sys.stderr.write("stub: the last line\n")
        sys.exit(3)
    elif HOW == "busy":
        end = time.time() + 4
        while time.time() < end:
            pass
out = [["True", []], ["True", []]] if mode == "all" else ["True", "True"]
print("FRESH " + json.dumps(out))
'''


def fresh_check_on_stub(mode, how):
    """fixtureless_fresh_check's result when its child of `mode` ("all" or "batch") behaves as `how` says. The hang
    window is 2 s. ALL_CAP and BATCH_CAP, the total-time limits the check once read, are set to 0.5 s, so a check
    that reads one again shows it."""
    import types

    def one():
        return True, ""

    def two():
        return True, ""

    members = _OrderedSet()
    members.update([one, two])
    stub = "STUCK, HOW = %r, %r\n" % (mode, how) + FRESH_STUB
    scope = dict(globals(), FRESH_CHILD=stub, FIXTURELESS_CHECKS=members, ALL_CAP=0.5, BATCH_CAP=0.5)
    with mock.patch.dict(os.environ, {"VERDICT_HANG_SECONDS": "2"}):
        return types.FunctionType(fixtureless_fresh_check.__code__, scope)()


def fresh_busy_child_check():
    """A child that prints nothing for longer than the hang window, and uses CPU all that time, is read to its end."""
    ok, note = fresh_check_on_stub("all", "busy")
    return ok is True, note


def fresh_silent_child_check():
    """A silent, idle child is stopped, and the note says it hung, for the all-built child and for a batch child."""
    notes = [fresh_check_on_stub(mode, "silent") for mode in ("all", "batch")]
    ok = all(not result and "stopped on a hang: no output or CPU for 2 s" in note for result, note in notes)
    return ok, " | ".join(note for _, note in notes)


def fresh_error_child_check():
    """A child that ends with an error gives its error, written last and to stderr, in the note, for both kinds of child."""
    notes = [fresh_check_on_stub(mode, "error") for mode in ("all", "batch")]
    ok = all(not result and "last line: stub: the last line" in note for result, note in notes)
    return ok, " | ".join(note for _, note in notes)


for _label, _check in (("fixtureless hang: a busy child past the window is read to its end", fresh_busy_child_check),
                       ("fixtureless hang: a silent child is stopped and named as hung", fresh_silent_child_check),
                       ("fixtureless hang: a child that ends with an error shows its last line", fresh_error_child_check)):
    LOG_CHECKS_EXTRA.append((_label, _check))
    LOG_FAMILY[_label] = "sections"
    FIXTURELESS_CHECKS.add(_check)
