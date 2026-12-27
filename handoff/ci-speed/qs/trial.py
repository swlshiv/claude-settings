"""The early-exit trial: each red merge queue run since a time, its first red job, and when the entry left the queue. Use: trial.py <since>"""
import json
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor


def gh(path):
    r = subprocess.run(["gh", "api", "repos/swlshiv/claude-settings/" + path], capture_output=True, text=True)
    return json.loads(r.stdout) if r.returncode == 0 else None


since = sys.argv[1]
runs = []
for page in range(1, 5):
    got = gh("actions/runs?event=merge_group&status=failure&per_page=50&page=%d&created=%%3E%s" % (page, since))
    if not got or not got["workflow_runs"]:
        break
    runs += got["workflow_runs"]


def read(run):
    pr = int(re.search(r"pr-(\d+)-", run["head_branch"]).group(1))
    jobs = [j for p in (1, 2) for j in ((gh("actions/runs/%d/jobs?per_page=100&page=%d" % (run["id"], p)) or {}).get("jobs") or [])]
    red = sorted((j["completed_at"], j["name"]) for j in jobs if j["conclusion"] == "failure" and j["name"] != "all-jobs-passed")
    last = max((j["completed_at"] for j in jobs if j["completed_at"]), default="?")
    left = [e["created_at"] for e in gh("issues/%d/events?per_page=100" % pr) or [] if e["event"] == "removed_from_merge_queue"]
    left = [t for t in left if t >= run["created_at"]][:1]
    checks = gh("commits/%s/check-runs?check_name=all-jobs-passed&per_page=20" % run["head_sha"]) or {}
    rollup = sorted((c["completed_at"] or "?", c["app"]["id"], c["conclusion"]) for c in checks.get("check_runs", []))
    return (run["created_at"], run["id"], pr, red[:2], last, left, rollup[:3])


with ThreadPoolExecutor(6) as pool:
    for row in sorted(pool.map(read, runs)):
        print("%s run %d pr %d\n   first red %s\n   last job end %s, left queue %s, rollup %s" % row)
print(len(runs), "red runs")
