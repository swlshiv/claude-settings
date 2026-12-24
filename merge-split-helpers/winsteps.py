"""List the Windows merge steps of a checks.yml by job. usage: winsteps.py FILE"""
import re
import sys

job = None
for i, line in enumerate(open(sys.argv[1], encoding="utf-8")):
    m = re.match(r"  ([a-z0-9-]+):$", line.rstrip("\n"))
    if m:
        job = m.group(1)
        if job.startswith("checks-windows-merge"):
            print("JOB", i + 1, job)
    if "merge/test_" in line and "run:" in line and "windows-merge" in (job or ""):
        print("  ", i + 1, line.strip()[:120])
    elif "test_merge_review_rounds" in line:
        print("   >>", i + 1, job, line.strip()[:160])
