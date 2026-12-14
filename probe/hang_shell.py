#!/usr/bin/env python3
# PROBE, not for merge. A default shell for GitHub Actions run steps: hang_shell.py [bash|pwsh|powershell] <script>.
# Runs the step's script as the runner's own shell handling would, copies its output through live, and stops it on a
# hang. The hang check is bin/verdict's, imported. $VERDICT_HANG_SECONDS: N; unset is the 600 s default; 0 is off.
import importlib.machinery, importlib.util, os, signal, subprocess, sys, tempfile, threading, time

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_loader = importlib.machinery.SourceFileLoader("verdict", os.path.join(ROOT, "bin", "verdict"))
verdict = importlib.util.module_from_spec(importlib.util.spec_from_loader("verdict", _loader))
_loader.exec_module(verdict)
_nowindow = verdict._nowindow


def command(shell, script):
    """The argv the runner would start. shell None is a step with no `shell:` key: `bash -e`, or pwsh on Windows."""
    if shell == "bash":
        return ["bash", "--noprofile", "--norc", "-e", "-o", "pipefail", script]
    if shell is None and os.name != "nt":
        return ["bash", "-e", script]
    # The runner adds these two lines to a pwsh script only for its built-in shells, so a custom shell must add them.
    with open(script, "rb") as f:
        body = f.read()
    with open(script + ".ps1", "wb") as f:
        f.write(b"$ErrorActionPreference = 'stop'\n" + body +
                b"\nif ((Test-Path -LiteralPath variable:\\LASTEXITCODE)) { exit $LASTEXITCODE }\n")
    return [shell or "pwsh", "-command", ". '%s.ps1'" % script]


def pump(src, log):
    """Copy the child's pipe to our stdout as bytes arrive; the log's size is what hang_check reads as output."""
    while True:
        b = os.read(src, 65536)
        if not b:
            return
        log.write(b)
        view = memoryview(b)
        while view:
            view = view[os.write(1, view):]


def main(args):
    script = args[-1]
    argv = command(args[0] if len(args) == 2 else None, script)
    argv[0] = _nowindow.resolve_program(argv[0])
    hang = verdict.hang_seconds() if "VERDICT_HANG_SECONDS" in os.environ else _nowindow.HANG_SECONDS_DEFAULT
    os.environ["HANG_SHELL"] = "1"  # probe only: a step can show that it ran under the wrapper
    if hang:
        _nowindow.warm_job_api()
    started, stopped, rc = time.time(), None, 1
    fd, path = tempfile.mkstemp(prefix="hang-shell-", suffix=".log")
    os.close(fd)
    with open(path, "ab", buffering=0) as log:
        # A pipe, not the log file itself: `> /dev/stderr` in a step would truncate a file.
        proc = _nowindow.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if hang:
            _nowindow.put_in_job(proc)
        copier = threading.Thread(target=pump, args=(proc.stdout.fileno(), log), daemon=True)
        copier.start()
        tick = min(120, max(1.0, hang / 4)) if hang else None
        watch = {"seen": 0, "quiet": None, "base": None}
        try:
            with _nowindow.forward_signals(proc):
                while True:
                    try:
                        rc = proc.wait(timeout=tick)
                        break
                    except subprocess.TimeoutExpired:
                        sample = verdict.hang_check(proc, log, watch, hang, time.monotonic())
                        if sample is not None and verdict.hang_stop(proc, log, 0, sample, full=True):
                            stopped, rc = sample, _nowindow.HANG_EXIT
                            break
        except KeyboardInterrupt:
            rc = 130
            _nowindow.kill_tree(proc, signal.SIGTERM)
            proc.kill()
        copier.join(5)  # a background process may hold the pipe open: do not wait for its end
    if stopped:
        line = _nowindow.hang_line(os.path.basename(script), rc, hang, "%.1fs" % (time.time() - started), path)
        print("\n" + "\n".join(verdict.tree_lines(stopped)))
        print("::error::" + line)
        print(line, flush=True)
    return 128 - rc if rc < 0 else rc


sys.exit(main(sys.argv[1:]))
