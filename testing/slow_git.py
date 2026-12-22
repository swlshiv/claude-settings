"""A fixture tree of bin/ and hooks/ whose hook read window is short, with a `git` that is slow and silent, for a case that
runs a real command outside a hook and judges whether its git reads outlast that window (decision hang-stop). POSIX only.

    slow_bin, log = slow_git.slow_tree(tree)   # run tree/bin/<command> with slow_bin first on PATH and SLOW_GIT_LOG=log
"""
import json
import os
import shutil

import tracked_tree

ROW = "hook-read-silence-seconds"  # the row of hooks/limits.json that holds a hook read's silence window
WINDOW = 1  # the fixture's window, in seconds
# Each git call's silence: past WINDOW and the old 10 s total-time cap, far under the stop of a process outside a hook.
DELAY = 12  # time-pinned-ok: how long a fixture's stand-in git stays silent; it stops and limits no run

# A killed call leaves a `start` line with no `done` line.
STAND_IN = """#!/bin/sh
echo "start $$ $*" >> "$SLOW_GIT_LOG"
/bin/sleep %d
echo "done $$" >> "$SLOW_GIT_LOG"
exec "%s" "$@"
"""


def slow_tree(dest):
    """Fill `dest` with the tree. -> (the folder that holds the slow `git`, the path of its log)."""
    tracked_tree.copy_tracked(dest, "bin", "hooks")
    limits = os.path.join(dest, "hooks", "limits.json")
    with open(limits, encoding="utf-8") as handle:
        data = json.load(handle)
    row = next(r for r in data["rows"] if r["id"] == ROW)
    row["value"] = WINDOW
    with open(limits, "w", encoding="utf-8") as handle:
        json.dump(data, handle)
    slow_bin = os.path.join(dest, "slow-bin")
    os.makedirs(slow_bin)
    stand_in = os.path.join(slow_bin, "git")
    with open(stand_in, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(STAND_IN % (DELAY, shutil.which("git")))
    os.chmod(stand_in, 0o755)
    return slow_bin, os.path.join(dest, "slow-git.log")


def reads(log):
    """(the argument text of each call that started, those among them that were stopped before they finished)."""
    with open(log, encoding="utf-8") as handle:
        lines = [line.split(None, 2) for line in handle.read().splitlines()]
    done = {line[1] for line in lines if line[0] == "done"}
    started = [line for line in lines if line[0] == "start"]
    return [line[2] for line in started], [line[2] for line in started if line[1] not in done]
