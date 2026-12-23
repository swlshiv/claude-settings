"""Throwaway probe: each leg runs one timed suite, as is, on the old test file, or on a mutant, and prints whether it went as expected."""
import multiprocessing
import os
import subprocess
import sys

COMPUTE = "CompileHangTest.test_a_child_that_computes_is_not_stopped"
PRINTS = "CompileHangTest.test_a_child_that_prints_is_not_stopped"
LEASE = ["python3", "hooks/test_lease.py"]
SIM = ["bash", "lint/test_sim_test.sh"]
CPU = ("bin/verdict", 'not _nowindow.cpu_advanced(w["base"], sample[1])', "True")
OUT = ("bin/verdict", 'if size != w["seen"]:', "if False:")
WAIT = ("bin/sim-test", 'kill -0 "$pid" 2>/dev/null ||', "false &&")
# leg: (command, mutant, take the test files of origin/main, CPU burners, expected: green, red or any)
LEGS = {
    "lease-green": (LEASE + ["CompileHangTest"], None, False, 0, "green"),
    "lease-green-loaded": (LEASE + [COMPUTE, PRINTS], None, False, 12, "green"),
    "lease-old-loaded": (LEASE + [COMPUTE, PRINTS], None, True, 12, "any"),
    "lease-mutant-stops-computing": (LEASE + [COMPUTE], CPU, False, 0, "red"),
    "lease-mutant-ignores-output": (LEASE + [PRINTS], OUT, False, 0, "red"),
    "lease-suite": (LEASE, None, False, 0, "any"),
    "sim-green": (SIM, None, False, 0, "green"),
    "sim-green-loaded": (SIM, None, False, 8, "green"),
    "sim-mutant-no-wait": (SIM, WAIT, False, 0, "red"),
}


def burn():
    while True:
        pass


if __name__ == "__main__":
    cmd, mutant, old, burners, want = LEGS[sys.argv[1]]
    if old:
        subprocess.run(["git", "checkout", "origin/main", "--", "hooks/test_lease.py", "lint/test_sim_test.sh"], check=True)
    if mutant:
        path, a, b = mutant
        text = open(path, encoding="utf-8").read()
        assert text.count(a) == 1, (path, text.count(a))
        open(path, "w", encoding="utf-8").write(text.replace(a, b))
    for _ in range(burners):
        multiprocessing.Process(target=burn, daemon=True).start()
    reds = 0
    for n in range(3 if cmd[0] == "python3" and len(cmd) > 2 else 1):
        done = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
        lines = [x for x in done.stdout.splitlines() if any(k in x for k in ("FAIL", "ERROR", "AssertionError", "not ok", "34 live", "Ran ", "OK"))]
        print("run %d exit %d\n  %s" % (n + 1, done.returncode, "\n  ".join(lines[-25:])), flush=True)
        reds += done.returncode != 0
    got = "red" if reds else "green"
    print("PROBE %s: %s (%d red), want %s" % (sys.argv[1], got, reds, want))
    os._exit(0 if want in ("any", got) else 1)
