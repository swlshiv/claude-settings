#!/usr/bin/env bash
# The shared queue-scope action's fixture suite. queue-scope.sh runs against a stub gh, so nothing reaches the network. action.yml's
# wiring is read and its run steps are run, and each stage output is read per event. ci-scope.sh runs the action folder's script and holds
# no second copy of the rules, and a lone copy of it (merge/merge.py --express, merge/combine_train.py) still works with no sibling, with
# the same stage answers. Each case prints ok or FAIL, and the exit is 0 only when every case is ok.
set -u
here="$(cd "$(dirname "$0")" && pwd)"
root="$(cd "$here/../.." && pwd)"
unset REPO BASE_REF GH_REPO GH_TOKEN GH_STUB_RULES GH_STUB_EXIT GH_STUB_RUNS GH_STUB_JOBS
# One run folder per test run (test-temp-standard): lint/_test_temp.py makes it under the repo's one temp root.
work=$(python3 -I -c 'import sys; sys.path.insert(0, sys.argv[1]); import _test_temp; print(_test_temp.run_folder())' "$root/lint") || work=""
[ -n "$work" ] || { echo "FAIL - run folder: lint/_test_temp.py made no run folder"; exit 1; }
mkdir -p "$work/bin" || { echo "FAIL - run folder: the folder could not be made"; exit 1; }  # the python step above may have removed it at its exit
trap 'rm -rf "$work"' EXIT
bad=0
ok() { echo "ok   $1"; }
no() { echo "FAIL $1"; bad=1; }

# The stub gh: logs its arguments. A runs read and a jobs read print the file $GH_STUB_RUNS or $GH_STUB_JOBS (a missing file is a failed
# read). Every other call prints $GH_STUB_RULES and exits $GH_STUB_EXIT.
cat > "$work/bin/gh" <<'STUB'
#!/usr/bin/env bash
printf '%s\n' "$*" >> "$GH_STUB_LOG"
case "$*" in
  *actions/workflows/*/runs*) exec cat "${GH_STUB_RUNS:-/nonexistent}" ;;
  *actions/runs/*/jobs*) exec cat "${GH_STUB_JOBS:-/nonexistent}" ;;
esac
printf '%s' "${GH_STUB_RULES:-}"
exit "${GH_STUB_EXIT:-0}"
STUB
chmod +x "$work/bin/gh"
export PATH="$work/bin:$PATH" GH_STUB_LOG="$work/gh.log"

queue='[{"type":"required_status_checks"},{"type":"merge_queue"}]'
# read_case <name> <want> <rules> <gh exit> <REPO> <BASE_REF> <wanted gh log>
read_case() {
  : > "$GH_STUB_LOG"; : > "$work/output"
  got=$(GH_STUB_RULES="$3" GH_STUB_EXIT="$4" REPO="$5" BASE_REF="$6" GITHUB_OUTPUT="$work/output" bash "$here/queue-scope.sh"); rc=$?
  calls=$(cat "$GH_STUB_LOG")
  [ "$got" = "$2" ] && ok "$1: prints $2" || no "$1: printed '$got', wanted $2"
  [ "$rc" -eq 0 ] && ok "$1: exits 0" || no "$1: exit $rc, wanted 0"
  [ "$calls" = "$7" ] && ok "$1: the gh calls are as wanted" || no "$1: gh was called with '$calls', wanted '$7'"
  [ ! -s "$work/output" ] && ok "$1: writes no GITHUB_OUTPUT" || no "$1: wrote GITHUB_OUTPUT, which the caller owns"
}
call='api repos/o/r/rules/branches/release?per_page=100'
read_case "a queue rule" true "$queue" 0 o/r release "$call"
read_case "no queue rule" false '[{"type":"required_status_checks"}]' 0 o/r release "$call"
read_case "gh fails after it prints a queue rule" false "$queue" 1 o/r release "$call"
read_case "invalid JSON" false '[{"type":"merge_queue"' 0 o/r release "$call"
read_case "an object, not a list" false '{"type":"merge_queue"}' 0 o/r release "$call"
read_case "an empty REPO" false "$queue" 0 "" release ""
read_case "an empty BASE_REF" false "$queue" 0 o/r "" ""

# action.yml: the wiring, then its run line with the action path filled in.
action="$here/action.yml"
has() { grep -qxF -- "$1" "$action" 2>/dev/null && ok "action.yml: $2" || no "action.yml: $2 is missing"; }
has '  using: composite' "the composite form"
has '    value: ${{ steps.read.outputs.queued }}' "the queued output read from the read step"
has '      id: read' "the step id read"
has '        GH_TOKEN: ${{ github.token }}' "GH_TOKEN from the job token"
has '        REPO: ${{ github.repository }}' "REPO from the repository"
has '        BASE_REF: ${{ github.base_ref }}' "BASE_REF from the base branch"

# The action as a caller runs it: each run step, with its env filled from a fake github context, then each declared output.
cat > "$work/stage.py" <<'PY'
import json, os, re, subprocess, sys
root, work, queue = sys.argv[1], sys.argv[2], sys.argv[3]
sys.path.insert(0, os.path.join(root, "lint"))
from test_green_head import checks_run  # the one home of the runs read fixture

here = os.path.join(root, "actions", "queue-scope")
with open(os.path.join(here, "action.yml"), encoding="utf-8") as f:
    text = f.read()
head_part, steps_part = text.split("\nruns:\n", 1)
OUTPUTS = dict(re.findall(r"^  (\w+):\n(?:    .*\n)*?    value: \$\{\{ steps\.([\w-]+\.outputs\.\w+) \}\}", head_part + "\n", re.M))
STEPS = re.split(r"^    - ", steps_part, flags=re.M)[1:]

HEAD = "b" * 40
PLAIN = '[{"type":"required_status_checks"}]'
bad = 0

def check(passed, name, why):
    global bad
    bad |= not passed
    print("ok   " + name if passed else "FAIL %s: %s" % (name, why))

def put(name, data):
    path = os.path.join(work, name)
    if data is None:
        return path + ".missing"
    with open(path, "w", encoding="utf-8") as f:
        f.write(data)
    return path

def action(context, rules, runs, jobs):
    """-> {output: value} of one run of the action. An output the action does not declare is absent."""
    def fill(value):
        def one(match):
            expr = match.group(1).strip()
            assert expr in context, "the fixture has no value for the expression %r" % expr
            return context[expr]
        return re.sub(r"\$\{\{(.*?)\}\}", one, value)

    caller = ("GH_", "GITHUB_")
    own = ("EVENT", "REPO", "BASE_REF", "DRAFT", "PR_ACTION", "PR", "PR_HEAD", "HEAD_SHA", "HEAD_REF", "BEFORE_RUN", "WORKFLOW", "REQUIRED_JOBS")
    base = {k: v for k, v in os.environ.items() if not (k.startswith(caller) and not k.startswith("GH_STUB")) and k not in own}
    base.update(GH_STUB_RULES=rules or PLAIN, GH_STUB_EXIT="1" if rules is None else "0",
                GH_STUB_RUNS=put("runs.json", None if runs is None else json.dumps({"workflow_runs": runs})),
                GH_STUB_JOBS=put("jobs.json", None if jobs is None else json.dumps(
                    {"jobs": [{"name": n, "status": "completed", "conclusion": c} for n, c in jobs.items()]})),
                GITHUB_ACTION_PATH=here, GITHUB_EVENT_NAME=context["github.event_name"], GITHUB_REPOSITORY=context["github.repository"],
                GITHUB_BASE_REF=context["github.base_ref"], GITHUB_RUN_ID=context["github.run_id"])
    wrote = {}
    for step in STEPS:
        lines = ("      " + step).split("\n")
        ident, env, script, block = "", {}, [], ""
        for line in lines:
            if block and (line.startswith("        ") or not line.strip()):
                if block == "run":
                    script.append(line[8:])
                elif line.strip() and not line.strip().startswith("#"):
                    key, value = line.strip().split(": ", 1)
                    env[key] = fill(value)
                continue
            block = ""
            if line.startswith("      id: "):
                ident = line[10:]
            elif line == "      env:":
                block = "env"
            elif line in ("      run: |", "      run: >"):
                block = "run"
            elif line.startswith("      run: "):
                script = [line[11:]]
            assert not line.startswith("      if: "), "the fixture cannot read a step if: (%s)" % line.strip()
        if not script:
            continue
        out = put("step-output", "")
        done = subprocess.run(["bash", "-e", "-o", "pipefail", put("step.sh", fill("\n".join(script)) + "\n")], cwd=work,
                              env=dict(base, **env, GITHUB_OUTPUT=out), capture_output=True, text=True, timeout=600)
        assert done.returncode == 0, "a run step exited %d: %s" % (done.returncode, done.stderr)
        with open(out, encoding="utf-8") as f:
            for line in f.read().splitlines():
                if "=" in line:
                    key, value = line.split("=", 1)
                    wrote["%s.outputs.%s" % (ident, key)] = value
    return {name: wrote.get(ref, "") for name, ref in OUTPUTS.items()}

def context(event, draft="", action_name=""):
    pr = event == "pull_request"
    return {"github.token": "test-token", "github.repository": "o/r", "github.event_name": event, "github.run_id": "9",
            "github.action_path": here, "github.base_ref": "release" if pr else "", "github.head_ref": "feat" if pr else "",
            "github.event.action": action_name, "github.event.pull_request.draft": draft,
            "github.event.pull_request.number": "7" if pr else "", "github.event.pull_request.head.sha": HEAD if pr else ""}

def run_of(run_id, conclusion="success", status="completed"):
    return checks_run(run_id, HEAD, conclusion, status, created="2026-12-13T10:00:%02dZ" % run_id)

NOW = run_of(9, None, "in_progress")
GREEN = [NOW, run_of(8)]
JOBS = {"scope": "success", "all-jobs-passed": "success"}
NAMES = ("queued", "pr_full", "draft_unqueued", "queued_ready", "draft_proven")

def expect(label, want, got):
    full = [{"t": "true", "f": "false"}[v] for v in want.split()]
    wrong = ["%s is %r, wanted %r" % (n, got.get(n), v) for n, v in zip(NAMES, full) if got.get(n) != v]
    check(not wrong, label, ", ".join(wrong))

# Each row: the event, its context, then the wanted NAMES with a queue rule, with none and with a failed read (t true, f false).
# Every row sees a green earlier run of this head, so only the ready run on a queued base may write draft_proven true.
ROWS = (
    ("a draft pull request", context("pull_request", "true", "synchronize"), "t f f f f", "f f t f f"),
    ("ready_for_review", context("pull_request", "false", "ready_for_review"), "t f f t t", "f t f f f"),
    ("a push after ready", context("pull_request", "false", "synchronize"), "t f f f f", "f t f f f"),
    ("merge_group", context("merge_group", action_name="checks_requested"), "f t f f f", "f t f f f"),
    ("push", context("push"), "f t f f f", "f t f f f"),
    ("workflow_dispatch", context("workflow_dispatch"), "f t f f f", "f t f f f"),
)
for event, ctx, with_queue, without in ROWS:
    for state, rules, want in (("a queue", queue, with_queue), ("no queue", PLAIN, without), ("a failed read", None, without)):
        expect("action.yml: %s, %s" % (event, state), want, action(ctx, rules, GREEN, JOBS))

ready = context("pull_request", "false", "ready_for_review")
for earlier, runs, jobs in (
        ("red", [NOW, run_of(8, "failure")], JOBS),
        ("red in all-jobs-passed", GREEN, {"scope": "success", "all-jobs-passed": "failure"}),
        ("running", [NOW, run_of(8, None, "in_progress")], JOBS),
        ("missing", [NOW], JOBS),
        ("unreadable in its runs read", None, JOBS),
        ("unreadable in its jobs read", GREEN, None)):
    expect("action.yml: ready_for_review, the draft run %s" % earlier, "t f f t f", action(ready, queue, runs, jobs))
sys.exit(bad)
PY
python3 -I "$work/stage.py" "$root" "$work" "$queue" || no "action.yml: the stage outputs"

# ci-scope.sh: it runs a script of this folder, and no code line of it reads the rules or decides the ready stage itself. Its comments may
# name the rule.
code=$(grep -v '^[[:space:]]*#' "$root/.github/scripts/ci-scope.sh")
case "$code" in *'actions/queue-scope/'*'.sh"'*) ok "ci-scope.sh runs a queue-scope script" ;; *) no "ci-scope.sh runs no queue-scope script" ;; esac
case "$code" in *'rules/branches'*) no "ci-scope.sh holds a second copy of the rules read" ;; *) ok "ci-scope.sh holds no second rules read" ;; esac
case "$code" in *'ready_for_review'*|*'BEFORE_RUN'*) no "ci-scope.sh holds a second copy of the ready-stage rules" ;; *) ok "ci-scope.sh holds no second ready-stage rules" ;; esac

# A lone copy of the real ci-scope.sh: a fixture repo whose main holds it and no queue-scope.sh. The merge tool's two readers run that
# copy, with REPO set and a gh that answers a queue rule, so the copy reaches its missing sibling. Only the ruling store reads of
# express_refusal are stubbed: its script run is real.
cat > "$work/lone.py" <<'PY'
import os, subprocess, sys, tempfile
root, work = sys.argv[1], sys.argv[2]
for folder in ("merge", "hooks", "lint"):
    sys.path.insert(0, os.path.join(root, folder))
import _test_git  # noqa: F401  test-run signing opt-out
import combine_train, layout, merge

tempfile.tempdir = work
repo = os.path.join(work, "lone")
os.makedirs(repo)

def git(*args):
    done = subprocess.run(["git", "-C", repo, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false", *args],
                          capture_output=True, text=True, timeout=600)
    assert done.returncode == 0, "fixture: git %s failed: %s" % (" ".join(args), done.stderr)

def put(rel, data):
    path = os.path.join(repo, *rel.split("/"))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)

git("init", "-q", "-b", "main")
for rel in (".github/scripts/ci-scope.sh", ".github/guard-inputs.txt", "hooks/guard-set.txt", "landed-dirs.txt"):
    with open(os.path.join(root, *rel.split("/")), "rb") as f:
        put(rel, f.read().replace(b"\r\n", b"\n"))
git("add", "-A")
git("commit", "-qm", "main")
git("checkout", "-q", "-b", "feat")
put("docs/notes/lone.md", b"- lone: a note\n")
git("add", "-A")
git("commit", "-qm", "prose")

bad = 0
def check(passed, name, got):
    global bad
    bad |= not passed
    print("ok   " + name if passed else "FAIL %s: got %r" % (name, got))

merge.fetch_branch = lambda *a, **k: "tip"
merge.ruled_store.has_ruling = lambda *a, **k: True
layout.record_branch = lambda *a, **k: "roadmap"
got = merge.express_refusal(repo, repo, "main", {"body": "Ruling: r1", "branch": "feat"})
check(got is None, "a lone copy: express_refusal passes a prose-only diff", got)
got = combine_train.scope_all_on(repo, "main", {1: ["docs/notes/lone.md"], 2: ["zz-no-arm-names-this"]})
check(got == {1: (False, ""), 2: (True, "")}, "a lone copy: scope_all_on reads both members", got)

# The stage answers of a lone copy, on a base whose rules hold a queue: it has no sibling to read them with.
names = ("pr_full", "draft_unqueued", "queued_ready", "draft_proven")
other = ("true", "false", "false", "false")
for label, event, draft, action, want in (
        ("a draft pull request", "pull_request", "true", "synchronize", ("false", "true", "false", "false")),
        ("ready_for_review", "pull_request", "false", "ready_for_review", other),
        ("a push after ready", "pull_request", "false", "synchronize", other),
        ("merge_group", "merge_group", "", "checks_requested", other),
        ("push", "push", "", "", other),
        ("workflow_dispatch", "workflow_dispatch", "", "", other)):
    out = os.path.join(work, "lone-output")
    open(out, "w").close()
    env = {k: v for k, v in os.environ.items() if k not in ("SCOPE_FILES", "GREEN_HEAD", "PR_HEAD", "HEAD_REF", "QUEUE_PROVEN")}
    env.update(EVENT=event, DRAFT=draft, PR_ACTION=action, PR="7", GITHUB_RUN_ID="9", BASE_REF="main" if event == "pull_request" else "",
               BASE_SHA="main" if event == "pull_request" else "", GITHUB_OUTPUT=out)
    done = subprocess.run(["bash", os.path.join(repo, ".github", "scripts", "ci-scope.sh")], cwd=repo, env=env,
                          capture_output=True, text=True, timeout=600)
    with open(out, encoding="utf-8") as f:
        wrote = dict(line.split("=", 1) for line in f.read().splitlines() if "=" in line)
    got = tuple(wrote.get(n) for n in names)
    check(done.returncode == 0 and got == want, "a lone copy: the stage answers of %s" % label, (done.returncode, got, done.stderr))
sys.exit(bad)
PY
GH_STUB_RULES="$queue" REPO=o/r python3 -I "$work/lone.py" "$root" "$work" || no "a lone copy of ci-scope.sh: the merge tool's readers"

exit "$bad"
