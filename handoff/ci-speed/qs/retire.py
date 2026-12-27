"""Start delay and length of the debt retire job in the newest merge queue runs."""
import json, subprocess, datetime as d
def gh(p):
    return json.loads(subprocess.run(["gh", "api", p], capture_output=True, text=True, check=True).stdout)
T = lambda s: d.datetime.fromisoformat(s.replace("Z", "+00:00"))
R = "repos/swlshiv/claude-settings/actions/"
n = 0
for page in (1, 2, 3):
    for run in gh(R + "runs?event=merge_group&per_page=100&page=%d" % page)["workflow_runs"]:
        if run["name"] != "checks" or run["conclusion"] not in ("success", "failure") or n >= 60:
            continue
        n += 1
        jobs = gh(R + "runs/%d/jobs?per_page=100" % run["id"])["jobs"]
        for j in jobs:
            if j["name"] == "Linux: debt retire check" and j["conclusion"] not in (None, "skipped"):
                s = T(run["run_started_at"]); a, b = T(j["started_at"]), T(j["completed_at"])
                ends = sorted((T(k["completed_at"]), k["name"]) for k in jobs if k["conclusion"] not in (None, "skipped") and k["name"] not in (j["name"], "all-jobs-passed", "ci-done"))
                print(run["head_branch"][25:36], run["conclusion"], j["conclusion"], "starts %.1f runs %.1f ends %.1f | last other job ends %.1f %s" % ((a-s).total_seconds()/60, (b-a).total_seconds()/60, (b-s).total_seconds()/60, (ends[-1][0]-s).total_seconds()/60, ends[-1][1][:40]))
print("runs read", n)
