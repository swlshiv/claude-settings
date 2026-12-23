#!/usr/bin/env python3
"""Generates the daily launchd agent that sweeps every repository.

Writes a `.plist` into `~/Library/LaunchAgents`. NOBODY COMMITS THAT FILE: it names an absolute
path on one machine. What the job runs, the default time, the flags, and the refusal to install
from a linked worktree live in `janitor/install_job.py`; read its docstring for why.

The LABEL is a fixed, generic string. It never names a worktree, a branch, or any path: launchd
identifies the agent by this label alone.

This installer only WRITES the plist and prints how to load it. It never changes a launchd job:
loading a machine-wide daily job is a separate, later act, on the owner's own word. Its one
`launchctl` call is a read-only `print` of its own job, once per install, so it can say when the
loaded job may predate the plist. The plist's PATH is there because launchd gives a job only
/usr/bin:/bin:/usr/sbin:/sbin, so the sweep could not find Homebrew's `gh`.

Usage:
    python3 janitor/install_launchd.py                 # write ~/Library/LaunchAgents/<label>.plist
    python3 janitor/install_launchd.py --hour 3 --minute 17

Testing overrides (never used by a real install): --repo-root, --library-dir.
"""
import argparse
import os
import plistlib
import sys
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import install_job  # noqa: E402  the shared core: command, default time, flags, worktree refusal
import _nowindow  # noqa: E402  (found because install_job puts hooks/ on sys.path) the one home of a no-window child start (hooks/_nowindow.py)

LABEL = "com.claude-settings.janitor.daily-sweep"
# The same on every machine: it holds no user folder.
JOB_PATH = "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"


def build_plist(repo_root: str, hour: int, minute: int, log_dir: str):
    # No --discover root: see janitor/install_job.py.
    return {
        "Label": LABEL,
        "ProgramArguments": install_job.sweep_command(repo_root),
        "StartCalendarInterval": {"Hour": hour, "Minute": minute},
        "RunAtLoad": False,
        "EnvironmentVariables": {"PATH": JOB_PATH},
        "StandardOutPath": os.path.join(log_dir, "launchd-sweep.log"),
        "StandardErrorPath": os.path.join(log_dir, "launchd-sweep.err.log"),
    }


def job_is_loaded() -> bool:
    """True when launchd knows this installer's job. A missing launchctl or a hang means not loaded."""
    uid = os.getuid() if hasattr(os, "getuid") else 0
    try:
        done = _nowindow.run(["launchctl", "print", "gui/%d/%s" % (uid, LABEL)],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             hang=_nowindow.hang_seconds_default())
    except (OSError, subprocess.TimeoutExpired):
        return False
    return done.returncode == 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    install_job.add_common_args(parser)
    parser.add_argument("--library-dir", default=None,
                         help="testing only: overrides ~/Library")
    args = parser.parse_args(argv)

    repo_root = install_job.resolve_repo_root(args)
    library_dir = os.path.abspath(args.library_dir) if args.library_dir \
        else os.path.expanduser("~/Library")

    refused = install_job.refuse_if_not_main_checkout(repo_root)
    if refused:
        return refused

    log_dir = install_job.janitor_dir()
    os.makedirs(log_dir, exist_ok=True)

    data = build_plist(repo_root, args.hour, args.minute, log_dir)
    launch_agents_dir = os.path.join(library_dir, "LaunchAgents")
    os.makedirs(launch_agents_dir, exist_ok=True)
    plist_path = os.path.join(launch_agents_dir, LABEL + ".plist")
    with open(plist_path, "wb") as handle:
        plistlib.dump(data, handle)

    print("Wrote %s" % plist_path)
    print("Load it with:   launchctl load -w %s" % plist_path)
    print("Unload it with: launchctl unload %s" % plist_path)
    if job_is_loaded():
        print("loaded job may predate this plist; reload with: launchctl unload %s && launchctl load -w %s"
              % (plist_path, plist_path))
    return 0


if __name__ == "__main__":
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "hooks"))
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    sys.exit(main())
