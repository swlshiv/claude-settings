"""Scripted answers for a `git fetch` child, for the cases of the one retry of a lost ref lock (hooks/git_reads.py retry_lock_loss).
A suite hands `scripted` the function that really starts a child and patches the result over it."""
import subprocess

import git_reads  # hooks/git_reads.py, on the caller's sys.path: the retry's own lock text and pause

# reply -> (exit code, stderr). "ok" answers a pass with no child; "real" runs the child. "landed" runs the child and, only when it
# passed, answers a lock loss: real git can complete an --unshallow and still lose a ref, and it prints the lock text above its last line.
ANSWERS = {"lock": (1, "error: %s 'refs/remotes/origin/main': is at a but expected b\n" % git_reads.FETCH_LOCK_LOSS),
           "other": (128, "fatal: fixture: the remote hung up\n"),
           "ok": (0, "")}
ANSWERS["landed"] = (1, ANSWERS["lock"][1] + "From fixture\n ! a..b  main -> origin/main  (unable to update local ref)\n")


def scripted(replies, real):
    """-> (fetches, stub). The stub stands in for `real` (_nowindow.run): each child with the word `fetch` in its argv is appended
    to `fetches` and takes the next of `replies`. A start past the list answers "ok", so a count shows an extra try. Every other
    child goes to `real`. The answer is text or bytes, as the caller asked its child for."""
    fetches = []

    def stub(argv, *args, **kwargs):
        if "fetch" not in argv:
            return real(argv, *args, **kwargs)
        fetches.append(list(argv))
        reply = replies[len(fetches) - 1] if len(fetches) <= len(replies) else "ok"
        if reply == "real":
            return real(argv, *args, **kwargs)
        if reply == "landed":
            done = real(argv, *args, **kwargs)
            if done.returncode:  # the child's own failure must reach the code under test, not the scripted lock text
                return done
        code, err = ANSWERS[reply]
        text = kwargs.get("text") or kwargs.get("encoding")
        return subprocess.CompletedProcess(argv, code, "" if text else b"", err if text else err.encode("utf-8"))

    return fetches, stub


def install(replies, record):
    """For a child process that runs the code under test (lint/test_ci_job.py's launcher): script its fetches, write each one's
    argv to `record`, one line each, and make the retry's pause zero."""
    import _nowindow
    git_reads.FETCH_LOCK_PAUSE = 0
    fetches, stub = scripted(replies, _nowindow.run)

    def logged(argv, *args, **kwargs):
        before = len(fetches)
        try:
            return stub(argv, *args, **kwargs)
        finally:
            if len(fetches) > before:
                with open(record, "a", encoding="utf-8") as f:
                    f.write(" ".join(fetches[-1]) + "\n")

    _nowindow.run = logged
