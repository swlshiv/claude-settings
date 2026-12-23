"""Probe only: the shell of a background step. It waits for one of the machine's CPU slots, then runs the step through bin/hang-shell."""
import os
import subprocess
import sys
import time

slots = int(os.environ.get("STEP_SLOTS") or os.cpu_count() or 1)
folder = os.path.join(os.environ["RUNNER_TEMP"], "slots")
os.makedirs(folder, exist_ok=True)


def take():
    """The open file whose lock is this step's slot. The lock ends with this process."""
    while True:
        for index in range(slots):
            handle = open(os.path.join(folder, str(index)), "a+b")
            try:
                if os.name == "nt":
                    import msvcrt
                    handle.seek(0)
                    msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                return handle
            except OSError:
                handle.close()
        time.sleep(0.25)


begin = time.time()
held = take()
got = time.time()
code = subprocess.call([sys.executable, os.path.join(os.environ["GITHUB_WORKSPACE"], "bin", "hang-shell"), *sys.argv[1:]])
print("slot: waited %.0f s, ran %.0f s, exit %d" % (got - begin, time.time() - got, code), flush=True)
sys.exit(code)
