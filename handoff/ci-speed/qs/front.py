"""What an early exit would have saved per red merge queue run: a post at each red that ends while the entry is at the
front (acts 1 to 4), and the extra from posting at the moment a red entry becomes the front (act 5).
An entry is at the front once the commit its group is built on is main. Use: front.py <since ISO>"""
import json
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime


def gh(path):
    r = subprocess.run(["gh", "api", "repos/swlshiv/claude-settings/" + path], capture_output=True, text=True)
    return json.loads(r.stdout) if r.returncode == 0 else None


def at(text):
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


since = sys.argv[1]
runs = []
for page in range(1, 9):
    got = gh("actions/runs?event=merge_group&status=failure&per_page=50&page=%d&created=%%3E%s" % (page, since))
    if got is None:
        sys.exit("unknown: the run list could not be read")
    if not got["workflow_runs"]:
        break
    runs += got["workflow_runs"]


def read(run):
    pr, base = re.search(r"pr-(\d+)-([0-9a-f]{40})", run["head_branch"]).groups()
    pages = [gh("actions/runs/%d/jobs?per_page=100&page=%d" % (run["id"], p)) for p in (1, 2)]
    pulls = gh("commits/%s/pulls" % base)
    events = gh("issues/%s/events?per_page=100" % pr)
    if None in pages or pulls is None or events is None:
        return ("unknown", run["id"], pr)
    jobs = [j for p in pages for j in p["jobs"]]
    reds = sorted(at(j["completed_at"]) for j in jobs if j["conclusion"] == "failure" and j["name"] != "all-jobs-passed")
    end = max(at(j["completed_at"]) for j in jobs if j["completed_at"])
    left = sorted(at(e["created_at"]) for e in events if e["event"] == "removed_from_merge_queue" and e["created_at"] >= run["created_at"])
    if left:
        end = min(end, left[0])
    landed = [p["merged_at"] for p in pulls if p.get("merge_commit_sha") == base and p["merged_at"]]
    if not landed:
        return ("never front", run["id"], pr)
    front = max(at(landed[0]), at(run["created_at"]))
    reds = [r for r in reds if r < end]
    if front >= end or not reds:
        return ("front too late, or no red job before the end", run["id"], pr)
    later = [r for r in reds if r >= front]
    plain = (end - later[0]).total_seconds() / 60 if later else 0
    full = (end - max(front, reds[0])).total_seconds() / 60
    return ("front", run["id"], pr, round(plain, 1), round(full - plain, 1))


with ThreadPoolExecutor(6) as pool:
    rows = list(pool.map(read, runs))
kinds = {}
for row in rows:
    kinds.setdefault(row[0], []).append(row[1:])
for kind, found in kinds.items():
    print(kind, len(found))
for row in sorted(kinds.get("front", [])):
    print("  run %d pr %s: saved by acts 1-4 %.1f min, more by act 5 %.1f min" % row)
front = kinds.get("front", [])
print("runs %d; acts 1-4: %.0f min over %d runs; act 5 adds %.0f min over %d runs" % (
    len(runs), sum(r[2] for r in front), sum(r[2] > 0 for r in front), sum(r[3] for r in front), sum(r[3] > 0.5 for r in front)))
