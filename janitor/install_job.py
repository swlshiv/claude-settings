#!/usr/bin/env python3
"""The shared core of the janitor's daily-job installers.

`install_launchd.py` (macOS, a launchd plist) and `install_schtasks.py` (Windows, a Task Scheduler
XML file) differ in one thing only: the file format they write and the command they print for the
owner to load it. Everything else lives here, once: what the job runs, when it runs by default,
the flags both accept, where the logs go, and the refusal to install from a linked worktree.

WHAT THE JOB RUNS is `sweep.py --confirm`, with no `--discover` root: `sweep.py` resolves its own
roots at run time (`janitor.roots` from settings.json, else `default_discover_roots()`), so an
installer-side root would be a second, stale copy of that list.

REFUSES A LINKED WORKTREE. A job file generated from a linked worktree would point at a folder
that the sweep itself may remove, leaving the scheduler retrying a missing path with nobody to
notice. An unreadable worktree answer refuses too: installing wrong is the mistake this
direction exists to avoid, and "install from the main checkout" costs nothing to ask for twice.
NOBODY COMMITS A GENERATED JOB FILE: it names an absolute path on one machine.

Neither installer changes a scheduler job. Loading a machine-wide daily job is a separate act, on
the owner's own word.
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(REPO_ROOT, "hooks"))  # also gives the installers `hooks/` modules such as _nowindow
import guard  # noqa: E402

DEFAULT_HOUR = 3
DEFAULT_MINUTE = 17


def sweep_command(repo_root: str):
    """The argv the daily job runs: the interpreter, `sweep.py`, and the one flag."""
    return [sys.executable, os.path.join(repo_root, "janitor", "sweep.py"), "--confirm"]


def int_in_range(low: int, high: int):
    """An argparse `type` that takes a whole number from LOW to HIGH and refuses any other, so the
    error names the range and no job file is written."""
    def parse(text):
        try:
            value = int(text)
        except ValueError:
            raise argparse.ArgumentTypeError("%r is not a whole number from %d to %d" % (text, low, high))
        if not low <= value <= high:
            raise argparse.ArgumentTypeError("%d is out of range: use %d-%d" % (value, low, high))
        return value
    return parse


def add_common_args(parser):
    """The flags both installers take. Each installer adds its own testing-only output folder flag."""
    parser.add_argument("--hour", type=int_in_range(0, 23), default=DEFAULT_HOUR,
                        help="local hour, 0-23 (default %d)" % DEFAULT_HOUR)
    parser.add_argument("--minute", type=int_in_range(0, 59), default=DEFAULT_MINUTE,
                        help="local minute, 0-59 (default %d)" % DEFAULT_MINUTE)
    parser.add_argument("--repo-root", default=None,
                        help="testing only: the checkout to treat as this installer's own")


def resolve_repo_root(args) -> str:
    return os.path.abspath(args.repo_root) if args.repo_root else REPO_ROOT


def janitor_dir() -> str:
    """The janitor's folder under the config folder: the launchd logs, the default task XML."""
    return os.path.join(guard.config_dir(), "janitor")


def refuse_if_not_main_checkout(repo_root: str):
    """Print the refusal and return 1 when `repo_root` is a linked worktree or cannot be read.
    Return None when it is an ordinary checkout."""
    worktree = guard.is_worktree(repo_root)
    if worktree is False:
        return None
    primary = guard.primary_checkout(repo_root)
    if worktree is True:
        head = "janitor: refusing to install from a linked worktree (%s)." % repo_root
    else:
        head = ("janitor: could not tell whether %s is a linked worktree; refusing rather "
                "than guess." % repo_root)
    remedy = "Install from the main checkout instead%s." % ((": " + primary) if primary else " (its main checkout)")
    print(head + " " + remedy, file=sys.stderr)
    return 1
