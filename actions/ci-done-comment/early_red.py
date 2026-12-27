#!/usr/bin/env python3
"""Posts the required check as failed on a merge group's head: early_red.py LABEL, with REPO, GROUP_SHA and RUN_URL set.

The conclusion is a fixed word, so this route can never post a pass. Each caller decides whether to post: comment.sh in a
failing job, and .github/scripts/cancel_closed_pr_runs.py for a red entry that became the front. A failed post warns and
exits 0: the failed job stays red. Python alone, so it runs on a Windows runner too.
"""
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "hooks"))
import _nowindow  # noqa: E402  no console window, and a hang stop (decision hang-stop)
from required_check import REQUIRED_CHECK  # noqa: E402  the one home of the required check's name
from utf8_streams import force_utf8_streams  # noqa: E402


def main():
    force_utf8_streams()
    run_url = os.environ["RUN_URL"]
    fields = {"name": REQUIRED_CHECK, "head_sha": os.environ["GROUP_SHA"], "status": "completed", "conclusion": "failure",
              "details_url": run_url, "output[title]": "CI job %s failed" % sys.argv[1], "output[summary]": run_url}
    # By path: Windows finds no .cmd by the bare name.
    argv = [shutil.which("gh") or "gh", "api", "-X", "POST", "repos/%s/check-runs" % os.environ["REPO"]]
    for key, value in fields.items():
        argv += ["-f", "%s=%s" % (key, value)]
    try:
        # The reply body is captured and dropped; a failed post's words still reach the job log.
        done = _nowindow.run(argv, hang=_nowindow.hang_seconds_default(), capture_output=True, text=True, errors="replace")
        sys.stderr.write(done.stderr)
        posted = done.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        posted = False
    if not posted:
        print("::warning::the early red check was not posted", flush=True)


if __name__ == "__main__":
    main()
