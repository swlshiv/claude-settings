#!/usr/bin/env bash
# The shared push-skip action's fixture suite. Static: action.yml is a composite with one decide step, which runs push-skip.py
# from the action path, is not continue-on-error, and reads WORKFLOW from inputs.workflow. Pinned: the script runs from a copy
# that holds only what it loads: actions/push-skip (the script and its action), lint/ (all_jobs_passed_rules.py and the readers it
# imports), hooks/shared_names.py (all_jobs_passed_rules.py imports the repo owner from it), hooks/utf8_streams.py (the two scripts switch
# their streams through it), .github/scripts/nightly-skip.py (the API
# reader push-skip.py loads by path) and this repo's checks.yml. That checks.yml is a decoy: a pinned child must never read it.
# hooks/required_check.py is not copied: no module the pinned run loads imports it.
# The calling workspace holds the child's checks.yml, CHILD_GOOD from lint/test_all_jobs_passed.py. api_get answers canned
# reads, so nothing reaches the network. Each case prints ok or FAIL, and the exit is 0 only when every case is ok.
set -u
here="$(cd "$(dirname "$0")" && pwd)"
root="$(cd "$here/../.." && pwd)"
# One run folder per test run (test-temp-standard): lint/_test_temp.py makes it under the repo's one temp root.
work=$(python3 -I -c 'import sys; sys.path.insert(0, sys.argv[1]); import _test_temp; print(_test_temp.run_folder())' "$root/lint") || work=""
[ -n "$work" ] || { echo "FAIL - run folder: lint/_test_temp.py made no run folder"; exit 1; }
mkdir -p "$work" || { echo "FAIL - run folder: the folder could not be made"; exit 1; }  # the python step above may have removed it at its exit
trap 'rm -rf "$work"' EXIT
bad=0
ok() { echo "ok   $1"; }
no() { echo "FAIL $1"; bad=1; }

# Static: the action's own wiring, read from action.yml.
action="$here/action.yml"
grep -qxE '  using: composite' "$action" && ok "static: action.yml is a composite" || no "static: action.yml is not a composite"
[ "$(grep -c '^    - name:' "$action")" -eq 1 ] && ok "static: the composite has one step" || no "static: the composite does not have exactly one step"
[ "$(grep -c '^      id: decide$' "$action")" -eq 1 ] && ok "static: the one step has id decide" || no "static: the step with id decide is missing"
grep -qxF '      run: python3 "${{ github.action_path }}/push-skip.py"' "$action" && ok "static: the step runs push-skip.py from the action path" \
  || no "static: the step does not run push-skip.py from the action path"
grep -q 'continue-on-error' "$action" && no "static: the step is continue-on-error, so a failed decision would not fail the job" \
  || ok "static: the step is not continue-on-error"
grep -qF 'WORKFLOW: ${{ inputs.workflow }}' "$action" && ok "static: WORKFLOW is set from inputs.workflow" \
  || no "static: WORKFLOW is not set from inputs.workflow"

# Pinned: a copy of the action and its readers only, then a workspace that holds the child's workflow.
pin="$work/pin"; caller="$work/caller"
mkdir -p "$pin/actions" "$pin/.github/scripts" "$pin/.github/workflows" "$caller/.github/workflows"
cp -r "$here" "$pin/actions/push-skip" && python3 -I -c 'import shutil, sys; shutil.copytree(sys.argv[1], sys.argv[2], ignore=shutil.ignore_patterns("__pycache__"))' "$root/lint" "$pin/lint" \
  && mkdir -p "$pin/hooks" && cp "$root/hooks/shared_names.py" "$root/hooks/utf8_streams.py" "$pin/hooks/" \
  && cp "$root/.github/scripts/nightly-skip.py" "$pin/.github/scripts/" && cp "$root/.github/workflows/checks.yml" "$pin/.github/workflows/checks.yml" \
  || { echo "FAIL - pin: the copy of the action and its readers failed"; exit 1; }
python3 -I -c 'import sys; sys.path.insert(0, sys.argv[1]); import test_all_jobs_passed as t; sys.stdout.write(t.CHILD_GOOD)' "$root/lint" \
  > "$caller/.github/workflows/checks.yml" || { echo "FAIL - fixture: lint/test_all_jobs_passed.py did not give CHILD_GOOD"; exit 1; }

# The macOS caller: this repo's checks.yml. Its macOS jobs run on a schedule and a dispatch only (owner, 01:33 CST Nov 16), so the map
# names no macOS job. Its entries are the fast-PR form (pr_full, ci-scope.sh): push-skip reads an entry only when it lacks that flag, so a
# pull request's named skip never proves a push, and push-skip reads none of checks.yml's entries.
[ "$(grep -c "^          scope-skips: '{" "$root/.github/workflows/checks.yml")" -eq 1 ] && ok "static: checks.yml's scope-skips map is one line" \
  || no "static: checks.yml's scope-skips map is not one line"
named=$(python3 -I -c 'import sys; sys.path.insert(0, sys.argv[1]); import all_jobs_passed_rules as r; print(len(r.scope_skips_map(open(sys.argv[2], encoding="utf-8").read())))' "$root/lint" "$root/.github/workflows/checks.yml") || named=0
[ "${named:-0}" -gt 0 ] && ok "static: checks.yml's scope-skips map names jobs" \
  || no "static: checks.yml's scope-skips map names no job"
pushed=$(python3 -I -c 'import importlib.util, sys
spec = importlib.util.spec_from_file_location("push_skip", sys.argv[1])
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
print(sorted(mod._scope_skips(sys.argv[2])))' "$here/push-skip.py" "$root/.github/workflows/checks.yml") || pushed="unread"
[ "$pushed" = "[]" ] && ok "static: push-skip reads no skip from checks.yml's scope-skips map" \
  || no "static: push-skip reads $pushed from checks.yml's scope-skips map, wanted none"
macos_caller="$work/macos_caller"
mkdir -p "$macos_caller/.github/workflows"
cp "$root/.github/workflows/checks.yml" "$macos_caller/.github/workflows/checks.yml" \
  || { echo "FAIL - fixture: the macOS caller could not be written"; exit 1; }

# The queue caller: CHILD_GOOD with two more jobs. checks-hooks has the fast-PR clause, so the daily's strict queue proof judges it, and
# checks-debt-retire is a lint job the proof does not judge. Both are needed by all-jobs-passed. The scope-skips map names checks-hooks with
# a flag push-skip reads. The step is spelled $/actions/all-jobs-passed, as the mapped caller's is (see mapped below).
queue_caller="$work/queue_caller"
mkdir -p "$queue_caller/.github/workflows"
cat > "$work/queue_caller.py" <<'PY'
import sys
sys.path.insert(0, sys.argv[1])
import test_all_jobs_passed as t
jobs_anchor = "  all-jobs-passed:\n"
needs_anchor = "      # - retired-job\n"
step_anchor = "          needs: ${{ toJSON(needs) }} # every job above\n"
pinned_uses = "swlshiv/claude-settings/actions/all-jobs-passed@" + t.CHILD_PIN
for anchor in (jobs_anchor, needs_anchor, step_anchor, pinned_uses):
    assert t.CHILD_GOOD.count(anchor) == 1, "the child's workflow changed: the queue caller must follow it (%r)" % anchor
hooks = "  checks-hooks:\n    runs-on: ubuntu-latest\n    if: ${{ needs.scope.outputs.pr_full != 'false' }}\n    steps:\n      - run: echo hooks\n"
debt = "  checks-debt-retire:\n    runs-on: ubuntu-latest\n    steps:\n      - run: echo debt\n"
text = t.CHILD_GOOD.replace(jobs_anchor, hooks + debt + jobs_anchor, 1)
text = text.replace(needs_anchor, needs_anchor + "      - checks-hooks\n      - checks-debt-retire\n", 1)
text = text.replace(pinned_uses, "$/actions/all-jobs-passed", 1)
text = text.replace(step_anchor, step_anchor + "          scope-skips: '{\"checks-hooks\":[\"code\"]}'\n", 1)
sys.stdout.write(text)
PY
python3 -I "$work/queue_caller.py" "$root/lint" > "$queue_caller/.github/workflows/checks.yml" \
  || { echo "FAIL - fixture: the queue caller could not be written"; exit 1; }
# P7: the queue caller's map reads back before any queue verdict is read from it.
qreadback=$(python3 -I -c 'import sys; sys.path.insert(0, sys.argv[1]); import all_jobs_passed_rules as r; print(sorted(r.scope_skips_map(open(sys.argv[2], encoding="utf-8").read())))' "$root/lint" "$queue_caller/.github/workflows/checks.yml") || qreadback=""
[ "$qreadback" = "['checks-hooks']" ] && ok "fixture: the queue caller's scope-skips map reads back as checks-hooks" \
  || no "fixture: the queue caller's scope-skips map reads back as $qreadback, wanted ['checks-hooks']"

# The scope-skips proof, on a literal map: the mapped caller is CHILD_GOOD with a scope-skips input that names lint, one of its own suite
# jobs. No macOS job is named, so these cases do not depend on the macOS jobs. The step keeps a child's pinned spelling, which the
# rules reader reads (scope_skips_raw in lint/all_jobs_passed_rules.py).
mapped="$work/mapped_caller"
mkdir -p "$mapped/.github/workflows"
cat > "$work/mapped.py" <<'PY'
import sys
sys.path.insert(0, sys.argv[1])
import test_all_jobs_passed as t
anchor = "          needs: ${{ toJSON(needs) }} # every job above\n"
pinned_uses = "swlshiv/claude-settings/actions/all-jobs-passed@" + t.CHILD_PIN
assert t.CHILD_GOOD.count(anchor) == 1 and t.CHILD_GOOD.count(pinned_uses) == 1, "the all-jobs-passed step changed: the map must follow it"
text = t.CHILD_GOOD.replace(anchor, anchor + "          scope-skips: '{\"lint\": [\"code\"]}'\n", 1)
sys.stdout.write(text)
PY
python3 -I "$work/mapped.py" "$root/lint" > "$mapped/.github/workflows/checks.yml" \
  || { echo "FAIL - fixture: the mapped caller could not be written"; exit 1; }
# P7: the map reads back from the mapped caller before any verdict is read from it.
readback=$(python3 -I -c 'import sys; sys.path.insert(0, sys.argv[1]); import all_jobs_passed_rules as r; print(sorted(r.scope_skips_map(open(sys.argv[2], encoding="utf-8").read())))' "$root/lint" "$mapped/.github/workflows/checks.yml") || readback=""
[ "$readback" = "['lint']" ] && ok "fixture: the mapped caller's scope-skips map reads back as lint" \
  || no "fixture: the mapped caller's scope-skips map reads back as $readback, wanted ['lint']"

# The driver: loads the pinned script, answers its reads from the case's canned routes, and prints the skip value it wrote.
cat > "$work/drive.py" <<'PY'
import contextlib, importlib.util, io, os, sys, urllib.parse
pin, caller, case, outdir = sys.argv[1:5]
mode = sys.argv[5] if len(sys.argv) > 5 else "push"  # "queue": the daily's strict reader, queue_run_proves, answers true or false
REPO, TREE, PUSH, BATCH, LANE = "owner/repo", "a" * 40, "c" * 40, "d" * 40, "e" * 40
ROLLUP, WHEN = "all-jobs-passed", "2026-11-12T10:00:00Z"


def run(name, conclusion="success"):
    return {"name": name, "status": "completed", "conclusion": conclusion, "started_at": WHEN}


def step(name, conclusion="success"):
    return {"name": name, "status": "completed", "conclusion": conclusion}


def job(name, conclusion="success", steps=None):
    return {"name": name, "status": "completed", "conclusion": conclusion,
            "steps": [step("Run")] if steps is None else steps}


JUDGED = "checks-hooks"  # the queue caller's one job the strict queue proof judges: its if ends in the fast-PR clause
RUNNER_ONLY = [step("Set up job"), step("Complete job")]  # the steps the runner adds to a job; the strict proof reads none of them as a step


def queue_jobs(judged=None, debt=None):
    """The jobs of a green merge queue group of the queue caller: `judged` is the judged job's row (green with a step by default), `debt` is
    the lint job checks-debt-retire's row (it ran only the runner's steps by default, the real shape), and the rest green with a step that
    ran. A case that judges the proof's gap on `judged` gives `debt` a step of its own, so only `judged` can be the gap."""
    judged = job(JUDGED) if judged is None else judged
    debt = job("checks-debt-retire", steps=RUNNER_ONLY) if debt is None else debt
    return [job(ROLLUP), job("scope"), job("lint"), job("test-mac"), judged, debt]


def batch_reads(runs=None):
    runs = [run(ROLLUP), run("lint"), run("test-mac")] if runs is None else runs
    return {"commits/%s/pulls" % PUSH: [{"head": {"ref": "batch-x", "sha": BATCH}}],
            "git/commits/%s" % BATCH: {"tree": {"sha": TREE}},
            "commits/%s/check-runs" % BATCH: {"check_runs": runs}}


def lane_reads(jobs=None):
    if jobs is None:
        jobs = [job(ROLLUP), job("lint"), job("test-mac"), job("publish", "skipped", steps=[])]
    return {"commits/%s/pulls" % PUSH: [{"head": {"ref": "lane-x", "sha": LANE}, "merged_at": WHEN}],
            "git/commits/%s" % LANE: {"tree": {"sha": TREE}},
            "actions/runs": {"workflow_runs": [{"id": 7, "name": "checks", "path": ".github/workflows/checks.yml", "event": "pull_request",
                                                "head_sha": LANE, "status": "completed", "conclusion": "success", "created_at": WHEN}]},
            "actions/runs/7/jobs": {"jobs": jobs}}


def queue_reads(jobs=None, runs=None):
    """The reads of a push commit that a merge queue group ran as its head, and no pull request covers: no pull request, the push's
    tree, and the group's checks.yml run and its jobs. `runs` replaces the runs read, so a case can give none."""
    if jobs is None:
        jobs = queue_jobs()
    if runs is None:
        runs = [{"id": 8, "name": "checks", "path": ".github/workflows/checks.yml", "event": "merge_group", "head_sha": PUSH,
                 "status": "completed", "conclusion": "success", "created_at": WHEN}]
    return {"commits/%s/pulls" % PUSH: [], "git/commits/%s" % PUSH: {"tree": {"sha": TREE}},
            "actions/runs": {"workflow_runs": runs}, "actions/runs/8/jobs": {"jobs": jobs}}


def repo_queue_jobs(changes=None):
    """The jobs of a green merge queue group of this repo's checks.yml (the pinned copy), split as the daily splits them: every job the
    queue starts passed with one step that ran, and the jobs that never run on a pull request skipped with no steps. `changes` maps a
    job to its conclusion, or to a (conclusion, steps) pair."""
    sys.path.insert(0, os.path.join(pin, "lint"))
    import all_jobs_passed_rules
    import test_windows_split
    with open(os.path.join(pin, ".github", "workflows", "checks.yml"), encoding="utf-8") as handle:
        text = handle.read()
    off = set(all_jobs_passed_rules.split_jobs(text)[1])
    rows = {name: ("skipped", []) if name in off else ("success", [step("Run")]) for name in sorted(test_windows_split.all_jobs(text))}
    for name, change in (changes or {}).items():
        rows[name] = change if isinstance(change, tuple) else (change, [] if change == "skipped" else [step("Run", change)])
    return [{"name": row(name), "status": "completed", "conclusion": conclusion, "steps": steps} for name, (conclusion, steps) in rows.items()]


def row(job_id):
    """The name the check row of job `job_id` carries in the pinned checks.yml, through the one map (lint/test_windows_split.py)."""
    sys.path.insert(0, os.path.join(pin, "lint"))
    import test_windows_split
    return test_windows_split.check_row_name(job_id)


def caller_jobs():
    """Every job of the calling workflow, and which of them are macOS jobs, read by the pinned copy's own reader (lint/test_windows_split.py)."""
    sys.path.insert(0, os.path.join(pin, "lint"))
    import test_windows_split
    with open(os.path.join(caller, ".github", "workflows", "checks.yml"), encoding="utf-8") as handle:
        return sorted(test_windows_split.all_jobs(handle.read())), set(test_windows_split.MACOS_JOBS)


def skipped_runs(jobs, skipped):
    """The check runs of a ready batch head: each job in `skipped` skipped, every other job passed."""
    return [run(row(name), "skipped" if name in skipped else "success") for name in jobs]


def skipped_jobs(jobs, skipped):
    """The jobs of a ready lone-lane run: each job in `skipped` skipped with no steps, every other job passed."""
    return [job(row(name), "skipped", steps=[]) if name in skipped else job(row(name)) for name in jobs]


ALL_JOBS, MACOS = caller_jobs()
SUITE = "checks-windows-rest"  # a suite job of checks.yml that no macOS rule names
CASES = {
    "green_batch": (batch_reads(), {}),
    "green_lane": (lane_reads(), {}),
    "skipped_suite": (lane_reads([job(ROLLUP), job("lint"), job("test-mac", "skipped", steps=[])]), {}),
    "skipped_step": (lane_reads([job(ROLLUP), job("lint", steps=[step("Run"), step("Lint tests", "skipped")]), job("test-mac")]), {}),
    "schedule": (lane_reads(), {"EVENT": "schedule"}),
    "dispatch": (lane_reads(), {"EVENT": "workflow_dispatch"}),
}
if case.startswith("macos"):  # the macOS cases read the caller's own jobs, so the suite job they refuse must be one of them
    assert SUITE in ALL_JOBS, "checks-windows-rest is not a job of checks.yml, so the refusal case would probe the wrong job"
CASES["macos_skipped_batch"] = (batch_reads(skipped_runs(ALL_JOBS, MACOS)), {})
CASES["macos_skipped_lane"] = (lane_reads(skipped_jobs(ALL_JOBS, MACOS)), {})
CASES["macos_and_suite_skipped_batch"] = (batch_reads(skipped_runs(ALL_JOBS, MACOS | {SUITE})), {})
# The scope-skips proof: the mapped caller names lint, so a skipped lint is proven only by the same run's scope job. Each case without a
# passing scope job, and each skipped job the map does not name, must stay a gap.
CASES["map_batch_proven"] = (batch_reads([run(ROLLUP), run("scope"), run("lint", "skipped"), run("test-mac")]), {})
CASES["map_batch_scope_failed"] = (batch_reads([run(ROLLUP), run("scope", "failure"), run("lint", "skipped"), run("test-mac")]), {})
CASES["map_batch_scope_absent"] = (batch_reads([run(ROLLUP), run("lint", "skipped"), run("test-mac")]), {})
CASES["map_batch_unnamed"] = (batch_reads([run(ROLLUP), run("scope"), run("lint"), run("test-mac", "skipped")]), {})
CASES["map_lane_proven"] = (lane_reads([job(ROLLUP), job("scope"), job("lint", "skipped", steps=[]), job("test-mac")]), {})
CASES["map_lane_scope_failed"] = (lane_reads([job(ROLLUP), job("scope", "failure"), job("lint", "skipped", steps=[]), job("test-mac")]), {})
CASES["map_lane_scope_absent"] = (lane_reads([job(ROLLUP), job("lint", "skipped", steps=[]), job("test-mac")]), {})
# No map at all (the empty state): the same run as map_batch_proven gives skip=false on the caller with no scope-skips input.
CASES["unmapped_batch_proven"] = (batch_reads([run(ROLLUP), run("scope"), run("lint", "skipped"), run("test-mac")]), {})
# The daily's queue proof (queue mode) on the queue caller: the group's run must pass every job the strict proof judges (JUDGED, with a step
# that ran), with no records-only skip and no judged job skipped by scope. The lint job the proof does not judge keeps the runner's steps only.
CASES["queue_green"] = (queue_reads(), {})
CASES["queue_records_only"] = (queue_reads([job(ROLLUP), job("scope"), job("lint", "skipped", steps=[]), job("test-mac", "skipped", steps=[]),
                                            job(JUDGED, "skipped", steps=[]), job("checks-debt-retire", "skipped", steps=[])]), {})
CASES["queue_scope_skipped"] = (queue_reads(queue_jobs(job(JUDGED, "skipped", steps=[]), job("checks-debt-retire"))), {})
CASES["queue_no_run"] = (queue_reads(runs=[]), {})
# A judged job that ended success with every step skipped ran nothing: the daily refuses it, the push path does not. checks-debt-retire
# gets a step of its own in these three, so the judged job is the only gap a case can see.
CASES["queue_judged_steps_skipped"] = (queue_reads(queue_jobs(job(JUDGED, steps=[step("Run", "skipped")]), job("checks-debt-retire"))), {})
# A judged job with no steps list, or a null one, shows no step ran: the daily refuses it, and the push path reads its conclusion only.
CASES["queue_judged_steps_missing"] = (queue_reads(queue_jobs({"name": JUDGED, "status": "completed", "conclusion": "success"},
                                                             job("checks-debt-retire"))), {})
CASES["queue_judged_steps_null"] = (queue_reads(queue_jobs(dict(job(JUDGED), steps=None), job("checks-debt-retire"))), {})
CASES["queue_repo_green"] = (queue_reads(repo_queue_jobs()), {})
# mutation-report is the one job whose steps a queue run never runs, so its empty steps leave a full repo queue run proven.
CASES["queue_repo_mutation_steps_skipped"] = (queue_reads(repo_queue_jobs({"mutation-report": ("success", [step("Run", "skipped")])})), {})
# The real shape of a repo queue run: checks-debt-retire on the runner's steps only, and mutation-report with every step skipped. Neither is
# judged by the strict proof, so the run still proves the daily.
CASES["queue_repo_real_shape"] = (queue_reads(repo_queue_jobs({"checks-debt-retire": ("success", RUNNER_ONLY),
                                                             "mutation-report": ("success", [step("Run", "skipped")])})), {})
routes, extra = CASES[case]


def api_get(url, token):
    path = urllib.parse.urlsplit(url).path.split("/repos/%s/" % REPO, 1)[1]
    if path not in routes:
        raise RuntimeError("no canned read for %s" % path)
    return routes[path]


spec = importlib.util.spec_from_file_location("push_skip_pinned", os.path.join(pin, "actions", "push-skip", "push-skip.py"))
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
module._nightly_skip().api_get = api_get
out = os.path.join(outdir, "out-" + case)
env = {"REPO": REPO, "GH_TOKEN": "t", "HEAD_SHA": PUSH, "PUSH_TREE": TREE, "GITHUB_WORKSPACE": caller, "GITHUB_OUTPUT": out}
env.update(extra)
if mode == "queue":
    proven, _ = module.queue_run_proves(env)
    print("true" if proven else "false")
    sys.exit(0)
printed = io.StringIO()
with contextlib.redirect_stdout(printed):
    module.main(env)
sys.stderr.write(printed.getvalue())
lines = [l.strip()[len("skip="):] for l in open(out, encoding="utf-8") if l.startswith("skip=")] if os.path.isfile(out) else []
print(lines[0] if len(lines) == 1 else "none")
PY

# Pinned cases: the script the copy carries decides from the caller's workspace, with its own readers.
pinned() { # pinned <case> <want> [the calling checkout, the child's by default]
  local got dir="${3:-$caller}"
  got=$(python3 -I "$work/drive.py" "$pin" "$dir" "$1" "$work" 2>"$work/$1.err") || got="error"
  if [ "$got" = "$2" ]; then ok "pinned: $1 gives skip=$2"
  else no "pinned: $1 gives skip=$got, wanted $2 ($(head -c 300 "$work/$1.err" | tr '\n' ' '))"; fi
}
pinned green_batch true
pinned green_lane true
pinned skipped_suite false
pinned skipped_step true
pinned schedule false
pinned dispatch false
pinned macos_skipped_batch true "$macos_caller"
pinned macos_skipped_lane true "$macos_caller"
pinned macos_and_suite_skipped_batch false "$macos_caller"
pinned map_batch_proven true "$mapped"
pinned map_batch_scope_failed false "$mapped"
pinned map_batch_scope_absent false "$mapped"
pinned map_batch_unnamed false "$mapped"
pinned map_lane_proven true "$mapped"
pinned map_lane_scope_failed false "$mapped"
pinned map_lane_scope_absent false "$mapped"
pinned unmapped_batch_proven false "$caller"

# The daily's strict reader (queue mode) answers proven or not for the group's run. Each case with a skip that the push path takes as
# proof is then pinned on the push path, so the same run is the control: the daily refuses what the push path accepts.
queued() { # queued <case> <want> [the calling checkout, the child's by default]
  local got dir="${3:-$caller}"
  got=$(python3 -I "$work/drive.py" "$pin" "$dir" "$1" "$work" queue 2>"$work/$1.queue.err") || got="error"
  if [ "$got" = "$2" ]; then ok "queued: $1 gives proven=$2 for the daily"
  else no "queued: $1 gives proven=$got for the daily, wanted $2 ($(head -c 300 "$work/$1.queue.err" | tr '\n' ' '))"; fi
}
queued queue_green true "$queue_caller"
queued queue_records_only false "$queue_caller"
queued queue_scope_skipped false "$queue_caller"
queued queue_no_run false "$queue_caller"
queued queue_judged_steps_skipped false "$queue_caller"
queued queue_judged_steps_missing false "$queue_caller"
queued queue_judged_steps_null false "$queue_caller"
pinned queue_records_only true "$queue_caller"
pinned queue_scope_skipped true "$queue_caller"
pinned queue_judged_steps_skipped true "$queue_caller"
pinned queue_judged_steps_missing true "$queue_caller"
pinned queue_judged_steps_null true "$queue_caller"
queued queue_repo_green true "$macos_caller"
queued queue_repo_mutation_steps_skipped true "$macos_caller"
queued queue_repo_real_shape true "$macos_caller"

exit "$bad"
