"""Length of each actions/checkout step in the newest finished runs. Use: checkouts.py <owner/repo> <runs>"""
import datetime as d
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor


def gh(path):
    return json.loads(subprocess.run(["gh", "api", path], capture_output=True, text=True, check=True).stdout)


def at(text):
    return d.datetime.fromisoformat(text.replace("Z", "+00:00"))


repo, want = sys.argv[1], int(sys.argv[2])
runs = []
page = 1
while len(runs) < want and page < 6:
    got = gh("repos/%s/actions/runs?status=completed&per_page=100&page=%d" % (repo, page))["workflow_runs"]
    runs += [r for r in got if r["name"] in ("checks", "Checks", "CI")]
    page += 1
runs = runs[:want]


def steps(run):
    try:
        return steps_of(run)
    except subprocess.CalledProcessError:
        print("unread run", run["id"])
        return []


def steps_of(run):
    out = []
    for p in (1, 2):
        jobs = gh("repos/%s/actions/runs/%d/jobs?per_page=100&page=%d" % (repo, run["id"], p))["jobs"]
        for job in jobs:
            for step in job["steps"] or []:
                if "actions/checkout" in step["name"] and not step["name"].startswith("Post") and step["started_at"] and step["completed_at"] \
                        and step["conclusion"] in ("success", "failure", "cancelled"):
                    out.append(((at(step["completed_at"]) - at(step["started_at"])).total_seconds(), step["conclusion"], job["name"],
                                run["id"], step["started_at"]))
        if len(jobs) < 100:
            break
    return out


with ThreadPoolExecutor(3) as pool:
    every = sorted(s for part in pool.map(steps, runs) for s in part)
good = [s[0] for s in every if s[1] == "success"]
print(repo, "runs", len(runs), "from", runs[-1]["created_at"], "to", runs[0]["created_at"], "checkouts", len(every))
print("success: n %d median %.0f p99 %.0f max %.0f s" % (len(good), good[len(good) // 2], good[int(len(good) * .99)], good[-1]))
print("over 45 s:")
for s in [s for s in every if s[0] > 45][-25:]:
    print("  %.0f s %s %s run %d %s" % s)
